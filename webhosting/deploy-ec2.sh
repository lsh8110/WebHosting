#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ ! -r "$1" ] || [ -z "$2" ]; then
    echo "Usage: sh deploy-ec2.sh /absolute/path/to/.env compose-project-name" >&2
    exit 1
fi
case "$1" in
    /*) env_file=$1 ;;
    *) echo "Use the absolute path to the existing .env file." >&2; exit 1 ;;
esac
project=$2
cd "$(dirname "$0")"
if [ "$(git branch --show-current)" != main ] || [ -n "$(git status --porcelain)" ]; then
    echo "Deployment requires a clean checkout of main." >&2
    exit 1
fi

compose() {
    docker compose --env-file "$env_file" -p "$project" -f compose.ec2.yml "$@"
}

git pull --ff-only origin main
ca_file=/root/webhosting/certs/sv-ca.crt
if [ ! -f "$ca_file" ] || [ ! -r "$ca_file" ]; then
    echo "인트라넷 CA 인증서 파일을 읽을 수 없습니다. $ca_file" >&2
    exit 1
fi
compose config --quiet
compose build web
compose run --rm --no-deps web python -c 'import os, ssl; ssl.create_default_context(cafile=os.environ["REQUESTS_CA_BUNDLE"])'
compose run --rm --no-deps web python manage.py check
compose run --rm --no-deps web python manage.py migrate --check
# Git이 교체한 Nginx 설정 파일을 다시 바인드한다.
compose up -d --no-build --force-recreate web nginx
compose ps
git log -1 --format='Deployed %h %s'
