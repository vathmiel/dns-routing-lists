# DNS & Routing Lists

[![Build DNS & Routing Lists](https://github.com/vathmiel/dns-routing-lists/actions/workflows/build.yml/badge.svg)](https://github.com/vathmiel/dns-routing-lists/actions/workflows/build.yml)

Автоматически обновляемый каждые **6 часов** генератор оптимизированных списков для личного DNS-резолвера и `sing-box` VPN.

Собранные артефакты публикуются в отдельную orphan-ветку **[`dist`](https://github.com/vathmiel/dns-routing-lists/tree/dist)** (всегда ровно 1 коммит — история репозитория не разрастается).

---

## Готовые списки и прямые ссылки

Актуальная статистика последней сборки и дата обновления: **[`MANIFEST.md`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/MANIFEST.md)** · **[`stats.json`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/stats.json)**

| Список | Назначение | Основная ссылка (`raw.githubusercontent.com`) | Все доступные форматы в ветке `dist` |
| :--- | :--- | :--- | :--- |
| **`comfort`** | DNS-фильтрация для пользователей VPN (минимум ложных срабатываний + RU/СНГ) | [`comfort/adblock.txt`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/comfort/adblock.txt) | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs`, `sing-box.json` |
| **`strict`** | Жёсткая DNS-фильтрация для себя (реклама, трекеры, безопасность, спам-TLD, сильный RU/СНГ) | [`strict/adblock.txt`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/strict/adblock.txt) | `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.srs`, `sing-box.json` |
| **`user-direct`** | Клиентская маршрутизация `direct` (RU/BY, пуши, игры) на основе `roscomvpn-routing` | [`user-direct/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/user-direct/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **`server-block`** | Серверная защита VPS (`reject`/`drop`: приватные сети и торренты) | [`server-block/sing-box.srs`](https://raw.githubusercontent.com/vathmiel/dns-routing-lists/dist/server-block/sing-box.srs) | `sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |

> **CDN-зеркало (jsDelivr):** любой файл из ветки `dist` также доступен по адресу `https://cdn.jsdelivr.net/gh/vathmiel/dns-routing-lists@dist/<путь>` (кэш до ~12 часов; у `raw.githubusercontent.com` кэш ~5 минут).

---

## Быстрое подключение

* **AdGuard Home / Pi-hole v6 / Blocky:** добавьте `comfort/adblock.txt` для профиля пользователей и `strict/adblock.txt` для личного профиля.
* **Клиентский `sing-box`:** подключите `user-direct/sing-box.srs` с `"download_detour": "proxy"` и `"update_interval": "6h"`.
* **Серверный `sing-box`:** подключите `server-block/sing-box.srs` с действием `"action": "reject"` (+ правило `protocol: ["bittorrent"]`).

Готовые конфиги для всех резолверов и `sing-box` находятся в **[docs/USAGE.md](docs/USAGE.md)**.

---

## Документация

| Документ | Содержание |
| :--- | :--- |
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | Схема пайплайна сборки, оптимизации (схлопывание поддоменов, CIDR, `$denyallow`, `OR`-логика `sing-box`) и публикация в ветку `dist` |
| **[docs/LISTS.md](docs/LISTS.md)** | Полный разбор источников каждого из 4 списков, отличия `comfort` и `strict`, RU/СНГ-логика и описание всех выходных форматов |
| **[docs/USAGE.md](docs/USAGE.md)** | Готовые примеры интеграции: AdGuard Home (2 профиля), Blocky, Pi-hole v6, Unbound/BIND (RPZ), SmartDNS, клиентский и серверный `sing-box` |
| **[docs/MAINTENANCE.md](docs/MAINTENANCE.md)** | Добавление исключений и доменов, подключение `HaGeZi Native Trackers`, разбор поломок, локальный запуск и нюансы GitHub Actions |

---

## Структура репозитория

```text
.
├── .github/workflows/build.yml   # Автосборка каждые 6 часов и публикация в orphan-ветку dist
├── config/
│   ├── comfort.compiler.json     # Источники @adguard/hostlist-compiler для comfort
│   ├── strict.compiler.json      # Источники @adguard/hostlist-compiler для strict
│   └── routing.json              # Категории roscomvpn-geosite / roscomvpn-geoip
├── lists/
│   ├── comfort-allow.txt         # Белый список comfort (1 домен на строку)
│   ├── comfort-deny.txt          # Доп. блокировки comfort
│   ├── strict-allow.txt          # Защитный белый список strict (auth/captcha/банки)
│   ├── strict-ru-telemetry.txt   # Курируемая RU/СНГ-телеметрия и счётчики для strict
│   ├── strict-deny.txt           # Доп. блокировки strict
│   ├── user-direct-extra.txt     # Доп. домены/CIDR в user-direct
│   ├── user-direct-exclude.txt   # Исключения из user-direct
│   ├── server-block-extra.txt    # Доп. домены/CIDR в server-block
│   └── server-block-exclude.txt  # Исключения из server-block
├── scripts/
│   ├── build.sh                  # Единый скрипт полной сборки
│   ├── prepare_exclusions.py     # Генерация regex-исключений из allowlist
│   ├── convert_dns.py            # Оптимизация и экспорт DNS-списков (5 форматов + TLD)
│   └── build_routing.py          # Слияние .srs из roscomvpn, сжатие CIDR и компиляция
└── docs/                         # Подробная документация
```
