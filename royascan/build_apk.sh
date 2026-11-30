#!/usr/bin/env bash
# Compila RoyaScan con la conexión al servidor (Supabase). Uso: bash build_apk.sh
set -e
source /d/dev/env.sh
cd "$(dirname "$0")"
SUPABASE_URL="https://urvayqkcraofleoffwkv.supabase.co"
SUPABASE_KEY="sb_publishable_h-4RRqUKcW4Dctqn3ojKgA_3lHHQnWV"   # clave publicable (pública por diseño)
flutter build apk --release --split-per-abi --dart-define=SUPABASE_URL=$SUPABASE_URL --dart-define=SUPABASE_KEY=$SUPABASE_KEY
flutter build apk --release --dart-define=SUPABASE_URL=$SUPABASE_URL --dart-define=SUPABASE_KEY=$SUPABASE_KEY
mkdir -p entrega
cp build/app/outputs/flutter-apk/app-arm64-v8a-release.apk entrega/RoyaScan-arm64.apk
cp build/app/outputs/flutter-apk/app-release.apk entrega/RoyaScan-universal.apk
echo "APK listos en royascan/entrega/"
