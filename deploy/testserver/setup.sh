#!/usr/bin/env bash
#
# Set up (or update) a password-protected test instance of "Vorarlberg
# mitdenken" on a fresh Ubuntu server. Run as root:
#
#   bash setup.sh test.example.org
#
# The script is safe to run again: existing secrets and the access password
# are kept, the code is updated and the containers are rebuilt.
#
# User-facing messages are in German because the script is run by the
# platform owner; comments and identifiers follow the repository convention.

set -euo pipefail

DOMAIN="${1:-}"
REPO_URL="${REPO_URL:-https://github.com/lederhoff/vorarlbergdenktmit.git}"
BRANCH="${BRANCH:-vorarlberg-design}"
APP_DIR="/opt/vorarlberg-mitdenken"
CONFIG_DIR="/etc/vorarlberg-mitdenken"
ENV_FILE="${CONFIG_DIR}/env"
CADDYFILE="${CONFIG_DIR}/Caddyfile"
HELPER="/usr/local/bin/vmd"

say() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

compose() {
    (cd "${APP_DIR}" && docker compose --env-file "${ENV_FILE}" \
        -f docker-compose.yml -f deploy/testserver/docker-compose.yml \
        --profile workers "$@")
}

check_preconditions() {
    [ "$(id -u)" -eq 0 ] || fail "Bitte als Benutzer root ausführen."
    [ -n "${DOMAIN}" ] || fail "Aufruf: bash setup.sh <domain>, z. B. bash setup.sh test.example.org"
    [[ "${DOMAIN}" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || fail "Ungültige Domain: ${DOMAIN}"
    [ -r /dev/tty ] || fail "Das Skript braucht ein Terminal für Eingaben."
}

install_packages() {
    say "Installiere Grundpakete und Docker (dauert einige Minuten)"
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq ca-certificates curl git openssl >/dev/null

    if ! command -v docker >/dev/null 2>&1; then
        install -m 0755 -d /etc/apt/keyrings
        curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
        chmod a+r /etc/apt/keyrings/docker.asc
        # shellcheck disable=SC1091
        codename="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${codename} stable" \
            > /etc/apt/sources.list.d/docker.list
        apt-get update -qq
        apt-get install -y -qq docker-ce docker-ce-cli containerd.io \
            docker-buildx-plugin docker-compose-plugin >/dev/null
    fi
    docker compose version >/dev/null || fail "Docker Compose konnte nicht installiert werden."
}

ensure_swap() {
    # Building the frontend needs more memory than a 2 GB server has.
    if [ -n "$(swapon --show --noheadings)" ]; then
        return
    fi
    say "Lege 4 GB Auslagerungsspeicher an"
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
}

check_dns() {
    local resolved server_ip answer
    resolved="$(getent ahostsv4 "${DOMAIN}" | awk '{print $1; exit}' || true)"
    server_ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") print $(i + 1)}' | head -n1)"
    if [ -n "${resolved}" ] && [ "${resolved}" = "${server_ip}" ]; then
        say "DNS in Ordnung: ${DOMAIN} zeigt auf ${server_ip}"
        return
    fi
    printf '\nACHTUNG: %s zeigt auf "%s", dieser Server hat die Adresse "%s".\n' \
        "${DOMAIN}" "${resolved:-nichts}" "${server_ip:-unbekannt}"
    printf 'Ohne passenden DNS-Eintrag kann kein HTTPS-Zertifikat ausgestellt werden.\n'
    read -r -p "Trotzdem fortfahren? (j/N) " answer < /dev/tty
    [ "${answer}" = "j" ] || fail "Abgebrochen. Bitte zuerst den DNS-Eintrag anlegen."
}

fetch_code() {
    if [ -d "${APP_DIR}/.git" ]; then
        say "Aktualisiere den Code (${BRANCH})"
        git -C "${APP_DIR}" fetch --depth 1 origin "${BRANCH}"
        git -C "${APP_DIR}" checkout -q -B "${BRANCH}" FETCH_HEAD
    else
        say "Lade den Code (${BRANCH})"
        git clone --depth 1 --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
    fi
}

write_config() {
    install -m 0700 -d "${CONFIG_DIR}"

    if [ ! -f "${ENV_FILE}" ]; then
        say "Erzeuge die Konfiguration"
        umask 077
        {
            echo "SITE_DOMAIN=${DOMAIN}"
            echo "SECRET_KEY=$(openssl rand -hex 32)"
            echo "CADDYFILE=${CADDYFILE}"
        } > "${ENV_FILE}"
    else
        # keep the secret, but follow a changed domain
        sed -i "s/^SITE_DOMAIN=.*/SITE_DOMAIN=${DOMAIN}/" "${ENV_FILE}"
    fi
    chmod 600 "${ENV_FILE}"

    if [ -f "${CADDYFILE}" ] && grep -q "^${DOMAIN} {" "${CADDYFILE}"; then
        return
    fi

    local access_user access_password access_password_again access_hash
    say "Zugangsschutz für die Testseite festlegen"
    printf 'Diese Zugangsdaten gibst du an alle weiter, die testen sollen.\n'
    read -r -p "Benutzername [test]: " access_user < /dev/tty
    access_user="${access_user:-test}"
    [[ "${access_user}" =~ ^[A-Za-z0-9._-]+$ ]] || fail "Der Benutzername darf nur Buchstaben, Ziffern, Punkt, Binde- und Unterstrich enthalten."
    while true; do
        read -r -s -p "Passwort (mindestens 12 Zeichen): " access_password < /dev/tty; echo
        read -r -s -p "Passwort wiederholen: " access_password_again < /dev/tty; echo
        if [ "${access_password}" != "${access_password_again}" ]; then
            echo "Die Passwörter stimmen nicht überein."
        elif [ "${#access_password}" -lt 12 ]; then
            echo "Das Passwort ist zu kurz."
        else
            break
        fi
    done

    # The password is passed on stdin so that it never shows up in the
    # process list or shell history.
    access_hash="$(printf '%s\n' "${access_password}" | docker run --rm -i caddy:2 caddy hash-password)"
    unset access_password access_password_again
    [[ "${access_hash}" == \$2* ]] || fail "Das Passwort konnte nicht verschlüsselt werden."

    umask 077
    {
        printf '%s {\n' "${DOMAIN}"
        printf '    encode gzip\n'
        printf '    header X-Robots-Tag "noindex, nofollow"\n'
        printf '    basic_auth {\n'
        printf '        %s %s\n' "${access_user}" "${access_hash}"
        printf '    }\n'
        printf '    reverse_proxy web:8004 {\n'
        printf '        # the access password must not reach the application\n'
        printf '        header_up -Authorization\n'
        printf '    }\n'
        printf '}\n'
    } > "${CADDYFILE}"
    # the proxy container runs as root and reads the file through a bind mount
    chmod 600 "${CADDYFILE}"
}

start_services() {
    say "Baue und starte die Plattform (beim ersten Mal 15 bis 30 Minuten)"
    compose up -d --build --wait --wait-timeout 900 \
        || fail "Der Start ist fehlgeschlagen. Details zeigt der Befehl: vmd logs"
    compose exec -T web python manage.py setup_test_instance --domain "${DOMAIN}"
}

create_admin() {
    local has_admin admin_email admin_name
    has_admin="$(compose exec -T web python manage.py shell -c \
        "from apps.users.models import User; print(User.objects.filter(is_superuser=True).exists())" | tail -n1)"
    if [ "${has_admin}" = "True" ]; then
        return
    fi
    say "Administrationskonto für die Plattform anlegen"
    read -r -p "Deine E-Mail-Adresse: " admin_email < /dev/tty
    read -r -p "Benutzername [admin]: " admin_name < /dev/tty
    compose exec web python manage.py create_verified_user \
        --email "${admin_email}" --username "${admin_name:-admin}" --superuser < /dev/tty
}

install_helper() {
    cat > "${HELPER}" <<HELPER_EOF
#!/usr/bin/env bash
# Helper for the test instance, installed by deploy/testserver/setup.sh.
set -euo pipefail
compose() {
    (cd "${APP_DIR}" && docker compose --env-file "${ENV_FILE}" \\
        -f docker-compose.yml -f deploy/testserver/docker-compose.yml \\
        --profile workers "\$@")
}
case "\${1:-}" in
    status) compose ps ;;
    logs) compose logs --tail "\${2:-100}" web worker proxy ;;
    update) bash "${APP_DIR}/deploy/testserver/setup.sh" "\$(grep '^SITE_DOMAIN=' "${ENV_FILE}" | cut -d= -f2)" ;;
    adduser)
        [ "\$#" -eq 3 ] || { echo "Aufruf: vmd adduser <email> <benutzername>"; exit 1; }
        compose exec web python manage.py create_verified_user --email "\$2" --username "\$3" ;;
    stop) compose stop ;;
    start) compose up -d ;;
    *) echo "Aufruf: vmd status | logs | update | adduser <email> <benutzername> | stop | start" ;;
esac
HELPER_EOF
    chmod 755 "${HELPER}"
}

main() {
    check_preconditions
    install_packages
    ensure_swap
    check_dns
    fetch_code
    write_config
    install_helper
    start_services
    create_admin

    say "Fertig"
    printf 'Die Testseite läuft unter: https://%s\n' "${DOMAIN}"
    printf 'Zuerst fragt der Browser nach dem Zugangsschutz, danach meldest du dich\n'
    printf 'auf der Plattform mit deinem Administrationskonto an.\n'
    printf 'Weitere Befehle: vmd status | logs | update | adduser | stop | start\n'
}

main
