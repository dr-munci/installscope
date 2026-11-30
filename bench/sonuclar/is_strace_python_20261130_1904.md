Hedef: `python3 -c import json, email.parser, http.client` (strace altında, 1 process, kayıp 0)

| olay | strace | eBPF | fark |
|---|---|---|---|
| execve | 1 | 1 | +0 |
| openat | 87 | 87 | +0 |
| connect | 0 | 0 | +0 |
