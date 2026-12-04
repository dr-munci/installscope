// izleyici.c — çekirdekte çalışan eBPF programı (bcc derler, collector.py yükler).
//
// Ne yapar: Yalnızca kurulum komutunun ve onun soyundan gelen process'lerin
// execve, openat ve connect olaylarını yakalayıp kullanıcı alanına gönderir.
//
// Neden filtre çekirdekte: Sistemde her saniye yüzlerce openat olur. Hepsini
// kullanıcı alanına taşıyıp orada elemek perf buffer'ı doldurur ve olay
// kaybına yol açar (M3, KG4). Bu yüzden "izlenen" adlı bir haritada kurulum
// ağacındaki PID'leri tutuyoruz ve ağaç dışındaki olayları hiç göndermiyoruz.

#include <linux/sched.h>

// Olay tipleri (collector.py'deki TIPLER ile aynı sıra)
#define TIP_EXEC    1
#define TIP_OPEN    2
#define TIP_CONNECT 3
#define TIP_FORK    4

// Adres aileleri: başlık dosyası eklememek için sayıları elle yazıyoruz
#define AILE_INET  2   // AF_INET  (IPv4)
#define AILE_INET6 10  // AF_INET6 (IPv6)

// Kullanıcı alanına giden tek olay kaydı.
struct olay {
    u64  ts_ns;       // çekirdek saati (açılıştan beri ns, monoton)
    u32  pid;         // process kimliği (tgid; thread'ler aynı pid'i paylaşır)
    u32  ppid;        // ebeveyn process (real_parent->tgid)
    u32  tip;         // TIP_EXEC / TIP_OPEN / TIP_CONNECT / TIP_FORK
    u32  bayrak;      // open/openat bayrakları (okuma mı yazma mı)
    s32  sonuc;       // openat: dönüş değeri (≥0 dosya tanımlayıcı, <0 -errno)
    u16  aile;        // connect: adres ailesi
    u16  port;        // connect: port (ağ bayt sırasıyla)
    u8   adres[16];   // connect: IPv4 (ilk 4 bayt) ya da IPv6 adresi
    char comm[16];    // process adı
    char detay[256];  // exec: program yolu, openat: dosya yolu
};

BPF_PERF_OUTPUT(olaylar);                 // kullanıcı alanına olay kanalı
BPF_HASH(izlenen, u32, u32, 16384);       // kurulum ağacındaki PID'ler
BPF_PERCPU_ARRAY(tampon, struct olay, 1); // olayı hazırlamak için çalışma alanı
BPF_PERCPU_ARRAY(dusen, u64, 1);          // tampona sığmadığı için düşen olay sayısı
// Neden tampon: struct olay ~330 bayt. eBPF yığını 512 bayt ile sınırlı;
// olayı yığında değil CPU başına ayrılmış bu alanda hazırlamak daha güvenli.

// Şu anki process kurulum ağacında mı?
static inline int izleniyor_mu(void) {
    u32 pid = bpf_get_current_pid_tgid() >> 32;  // üst 32 bit = tgid
    return izlenen.lookup(&pid) != 0;
}

// Boş bir olay kaydı hazırlar ve ortak alanları (zaman, pid, ppid, ad) doldurur.
// ppid'i çekirdekten okuyoruz: kısa ömürlü process bitince /proc/<pid> kaybolur.
// Olayı perf buffer'a gönderir; tampon doluysa düşen olayı kendimiz sayarız.
// Neden kendi sayacımız: çekirdek düşen olayları kullanıcı alanına bir "LOST"
// kaydıyla bildirir, ama bu kaydı ancak tamponda yeniden yer açılıp bir sonraki
// olay yazılırken ekler. İzlenen komut bitip yeni olay gelmezse LOST kaydı hiç
// yazılmaz ve kayıp görünmez (KG6'da 46 000 olay böyle kayboldu, "0 kayıp"
// raporlandı). perf_submit'in dönüş değeri ise anında ve kesin.
static inline void gonder(void *ctx, struct olay *o) {
    if (olaylar.perf_submit(ctx, o, sizeof(*o)) < 0) {
        u32 sifir = 0;
        u64 *n = dusen.lookup(&sifir);
        if (n)
            (*n)++;  // CPU başına ayrı sayaç olduğu için kilit gerekmez
    }
}

static inline struct olay *olay_baslat(u32 tip) {
    u32 sifir = 0;
    struct olay *o = tampon.lookup(&sifir);
    if (!o)
        return 0;
    __builtin_memset(o, 0, sizeof(*o));
    struct task_struct *t = (struct task_struct *)bpf_get_current_task();
    o->ts_ns = bpf_ktime_get_ns();
    o->pid = bpf_get_current_pid_tgid() >> 32;
    o->ppid = t->real_parent->tgid;
    o->tip = tip;
    bpf_get_current_comm(&o->comm, sizeof(o->comm));
    return o;
}

// fork/clone: ebeveyn izleniyorsa çocuğu da izlenenlere ekle.
// Böylece ağaç kendiliğinden büyür: pip → python → gcc → ... hepsi yakalanır.
//
// Ayrıca bir "fork" olayı yazıyoruz. Neden: exec etmeyen bir alt process
// (ör. kabuk betiğinin açtığı alt kabuk) kendisi hiçbir olay üretmeyebilir;
// o zaman onun çocuklarının ebeveyni ağaçta "görünmez" kalırdı (H2'de cut ve
// tr'nin ebeveyni 12766 böyleydi). fork olayı bu bağı kaydeder.
// Not: thread oluşturmak da bu tracepoint'i tetikler; çocuk o zaman bir thread
// kimliğidir. Ağaç kurucu hiç olayı ve çocuğu olmayan bu düğümleri atar.
TRACEPOINT_PROBE(sched, sched_process_fork) {
    u32 ebeveyn = args->parent_pid;
    if (izlenen.lookup(&ebeveyn) == 0)
        return 0;
    u32 cocuk = args->child_pid;
    u32 bir = 1;
    izlenen.update(&cocuk, &bir);

    struct olay *o = olay_baslat(TIP_FORK);
    if (!o)
        return 0;
    o->pid = cocuk;                                // doğan process
    o->ppid = bpf_get_current_pid_tgid() >> 32;    // onu doğuran process (tgid)
    gonder(args, o);
    return 0;
}

// Process (ya da thread) bitince haritadan sil.
// Neden: PID'ler yeniden kullanılır; silmezsek alakasız bir process aynı
// PID'i alıp yanlışlıkla izlenebilir.
TRACEPOINT_PROBE(sched, sched_process_exit) {
    u32 tid = bpf_get_current_pid_tgid();  // alt 32 bit = thread kimliği
    izlenen.delete(&tid);
    return 0;
}

// Aşağıdaki üç probe, collector.py'nin ayar dosyasına göre verdiği
// -DIZLE_EXEC / -DIZLE_OPEN / -DIZLE_CONNECT tanımlarıyla açılır.
// Tanımlanmayan tipin kodu önişlemcide silinir; bcc onu hiç bağlamaz,
// yani o olay için çekirdekte hiçbir iş yapılmaz (ör. M1'de open kapatılabilir).

#ifdef IZLE_EXEC
// execve başarılı oldu: yeni program yüklendi.
TRACEPOINT_PROBE(sched, sched_process_exec) {
    if (!izleniyor_mu())
        return 0;
    struct olay *o = olay_baslat(TIP_EXEC);
    if (!o)
        return 0;
    TP_DATA_LOC_READ_STR(o->detay, filename, sizeof(o->detay));
    gonder(args, o);
    return 0;
}
#endif

#ifdef IZLE_OPEN
// Dosya açma: openat sistem çağrısı.
//
// Neden syscalls:sys_enter_openat DEĞİL: Çekirdek 7.0'da bu tracepoint dosya
// adını kullanıcı belleğinden olayın içine kendisi kopyalıyor (format dosyasında
// yeni "__filename_val" alanı). Bizim bcc programımız bu tracepoint'ten olayların
// çoğunu alamadı: strace 99 openat sayarken biz 0 yakaladık (docs/ortam.md).
//
// Bunun yerine her sistem çağrısında tetiklenen raw_syscalls tracepoint'lerini
// kullanıyoruz. Bunlarda dize kopyalama yok; yalnızca çağrı numarası ve
// argümanlar var. Girişte dosya adının ADRESİNİ saklıyoruz, çıkışta o
// adresten adı okuyoruz. Çıkışta çekirdek adı zaten okumuş olduğu için
// sayfa bellektedir ve okuma başarılı olur. Ayrıca dönüş değerini (açma
// başarılı mı) de öğrenmiş oluyoruz.
//
// Neden yalnızca openat: glibc'nin open() fonksiyonu da openat sistem
// çağrısını kullanır (strace'te 100 satırın hepsi openat'tı). Eski open
// çağrısını da eklemek dallanma getiriyor; ilk denemede derleyicinin
// birleştirdiği dallar eBPF doğrulayıcısına takıldı.
//
// Çağrı numarası x86_64 içindir (VM amd64).
#define CAGRI_OPENAT 257

struct istek {
    u64 dosya;   // dosya adının kullanıcı alanındaki adresi
    u32 bayrak;  // açma bayrakları
};
BPF_HASH(acik_istek, u32, struct istek, 16384);  // thread kimliği → bekleyen açma

// openat(dizin, dosya, bayrak, kip): args[1] = dosya, args[2] = bayrak
TRACEPOINT_PROBE(raw_syscalls, sys_enter) {
    if (args->id != CAGRI_OPENAT)
        return 0;  // en ucuz kontrol önce: diğer tüm sistem çağrıları burada döner
    if (!izleniyor_mu())
        return 0;
    struct istek i = {};
    i.dosya = args->args[1];
    i.bayrak = args->args[2];
    u32 tid = bpf_get_current_pid_tgid();  // alt 32 bit = thread kimliği
    acik_istek.update(&tid, &i);
    return 0;
}

TRACEPOINT_PROBE(raw_syscalls, sys_exit) {
    if (args->id != CAGRI_OPENAT)
        return 0;
    u32 tid = bpf_get_current_pid_tgid();
    struct istek *i = acik_istek.lookup(&tid);
    if (!i)
        return 0;  // girişini görmediğimiz (izlenmeyen) bir çağrı
    struct olay *o = olay_baslat(TIP_OPEN);
    if (o) {
        o->bayrak = i->bayrak;
        o->sonuc = args->ret;
        bpf_probe_read_user_str(&o->detay, sizeof(o->detay), (const char *)i->dosya);
        gonder(args, o);
    }
    acik_istek.delete(&tid);
    return 0;
}
#endif

#ifdef IZLE_CONNECT
// connect çağrısı: yalnızca IPv4/IPv6 bağlantılarını kaydediyoruz
// (yerel UNIX soketleri ağ bağlantısı değil).
TRACEPOINT_PROBE(syscalls, sys_enter_connect) {
    if (!izleniyor_mu())
        return 0;
    u16 aile = 0;
    const char *sa = (const char *)args->uservaddr;
    bpf_probe_read_user(&aile, sizeof(aile), sa);  // sockaddr'ın ilk 2 baytı
    if (aile != AILE_INET && aile != AILE_INET6)
        return 0;
    struct olay *o = olay_baslat(TIP_CONNECT);
    if (!o)
        return 0;
    o->aile = aile;
    // sockaddr_in ve sockaddr_in6'da port 2. bayttan başlar.
    bpf_probe_read_user(&o->port, sizeof(o->port), sa + 2);
    if (aile == AILE_INET)
        bpf_probe_read_user(&o->adres, 4, sa + 4);   // sin_addr
    else
        bpf_probe_read_user(&o->adres, 16, sa + 8);  // sin6_addr
    gonder(args, o);
    return 0;
}
#endif
