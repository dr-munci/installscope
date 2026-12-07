#!/usr/bin/env bash
# Savunmada seçilen kırılma kartını kısa sürümüyle çalıştırır (her biri 1 dakikanın altında).
# Kart betikleri aynıdır; HIZLI=1 yalnızca uzun koşuları atlar ve yükü küçültür.
#
# Kullanım (depo kökünden):  sudo bash bench/kirilma/savunma.sh KG4
#                            sudo bash bench/kirilma/savunma.sh AG
set -u
BURASI="$(dirname "$0")"
KART="$(echo "${1:-}" | tr '[:lower:]' '[:upper:]')"
case "$KART" in
    KG1|KG2|KG3|KG4|KG5|KG6) BETIK="$BURASI/$(echo "$KART" | tr '[:upper:]' '[:lower:]').sh" ;;
    AG) BETIK="$BURASI/kg_ag.sh" ;;
    *) echo "kullanım: sudo bash $0 KG1|KG2|KG3|KG4|KG5|KG6|AG"; exit 1 ;;
esac
time HIZLI=1 bash "$BETIK"
