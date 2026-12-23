# Справочник списков и форматов

Проект генерирует **6 независимых списков**, разделяя ответственность между DNS-резолвером (`comfort`, `strict`), клиентской маршрутизацией (`user-proxy`, `user-direct`) и серверным `sing-box` (`server-block`, `server-warp`).

---

## 1. `comfort` — DNS-список для пользователей VPN

**Философия:** максимальный комфорт и отсутствие поломок (банки, маркетплейсы, Госуслуги, кэшбэки, Smart TV, мобильные приложения) при надёжном вырезании назойливой рекламы, базовых трекеров (включая RU/СНГ) и явных угроз.

| Источник | Роль |
| :--- | :--- |
| **OISD Big** (`https://big.oisd.nl/`) | Глобальная база рекламы и трекеров с философией *zero false positives* |
| **AdGuard DNS Filter** (`AdGuardSDNSFilter`) | Официальный DNS-валидированный фильтр AdGuard; закрывает рекламные сети, мобильные SDK и трекеры Рунета/СНГ, которые OISD пропускает |
| **HaGeZi TIF Medium** (`tif.medium.txt`) | Активный фишинг, скам, малварь без агрессивной блокировки новых хостингов |
| **HaGeZi Referral Allowlist** (`whitelist-referral.txt`) | Автоматически исключает реферальные и кэшбэк-домены, чтобы не ломались переходы с витрин и поисковиков |
| [`lists/comfort-allow.txt`](../lists/comfort-allow.txt) | Защищённые критичные RU/СНГ-домены (авторизация Яндекс/VK, капчи, Госуслуги) + ваши исключения |
| [`lists/comfort-deny.txt`](../lists/comfort-deny.txt) | Ваши точечные доп. блокировки |

---

## 2. `strict` — жёсткий DNS-список для личного профиля

**Философия:** максимальная зачистка рекламы, глубокой аналитики, телеметрии, вредоносных хостингов, спам-зон и RU/СНГ-трекеров. При occasional false positive вы готовы добавить поддомен в `lists/strict-allow.txt`.

| Источник | Роль |
| :--- | :--- |
| **HaGeZi Multi Pro++** (`pro.plus.txt`) | Агрессивная глобальная база (реклама, трекеры, аналитика, CNAME-оптимизация, региональные апстримы) |
| **HaGeZi TIF Full** (`tif.txt`) | Полный агрегатор угроз (URLHaus, Phishing Army, ThreatFox и др.) |
| **HaGeZi Badware Hoster** (`hoster.txt`) | Хостинг-площадки, массово используемые для вредоносов и фишинга |
| **HaGeZi Most Abused TLDs** (`spam-tlds.txt`) | ~430+ злоупотребляемых TLD с сохранением `$denyallow` / `rpz-passthru.` для легитимных сайтов |
| **AdGuard DNS Filter** (`AdGuardSDNSFilter`) | Дополнительное DNS-покрытие рекламных сетей и мобильных трекеров |
| **AdGuard Russian Filter** (`1_optimized.txt` через `Validate`) | Автоматически извлечённый DNS-безопасный срез доменных правил Рунета (косметика и модификаторы отбрасываются) |
| [`lists/strict-ru-telemetry.txt`](../lists/strict-ru-telemetry.txt) | Курируемый слой рекламы, счётчиков и телеметрии экосистем СНГ (Яндекс Метрика / AppMetrica / РСЯ, VK / Mail.ru / myTarget, Сбер Ads / Clickstream, Rambler, AdFox, AdRiver, тизерки) |
| [`lists/strict-allow.txt`](../lists/strict-allow.txt) | «Неприкасаемый» белый список (авторизация, OAuth, SmartCaptcha, Госуслуги) |
| [`lists/strict-deny.txt`](../lists/strict-deny.txt) | Ваши личные дополнительные блокировки |

> **Почему в `strict` не добавлены сырые `RUAdList` и `cntblock.txt`?**
> Они написаны для браузерных расширений и содержат правила с путями и модификаторами (`$third-party`, `$domain=...`). В DNS это ломает авторизацию и виджеты на крупных сайтах. Вместо них используется валидированный срез `AdGuard Russian` + контролируемый `strict-ru-telemetry.txt`.

> **Опционально — телеметрия ОС/устройств:** вы можете добавить нужные файлы `HaGeZi Native Trackers` (Windows, Apple, Samsung, Xiaomi, LG webOS и др.) в `config/strict.compiler.json` — подробнее в [docs/MAINTENANCE.md](MAINTENANCE.md).

---

## 3. `user-proxy` — клиентский приоритетный обход (`proxy`, ставить ВЫШЕ `user-direct`)

В инвертированной схеме (`user-direct` → `direct`, `final` → `proxy`) правило `user-proxy` ставится **до `user-direct`** и решает реальные конфликты маршрутизации:
* **YouTube (GGC):** российские кэш-серверы Google попадают в `geoip:direct` внутри `user-direct` — `user-proxy` перехватывает их раньше и не даёт видеопотокам уйти в `direct` под ТСПУ.
* **Microsoft Copilot / Designer / Xbox:** в `user-direct` входит `microsoft.srs`, поэтому без `user-proxy` выше него Copilot и Xbox получают гео-блок.
* **Habr / 4PDA:** выведены из-под ограничений для RU IP раньше `geoip:direct`.
* **Twitch Ads:** `twitch-ads` гарантированно уходит в `proxy` для 1080p+ без рекламы.

| Источник | Содержимое |
| :--- | :--- |
| `roscomvpn-geosite` | `youtube`, `telegram`, `github`, `google-play`, `twitch-ads`, `category-geoblock-ru`, `google-deepmind` |
| [`lists/user-proxy-extra.txt`](../lists/user-proxy-extra.txt) | Сервисы, которых нет в `roscomvpn-geosite`: **Discord**, **Meta** (Instagram, Facebook, Threads, WhatsApp), **X/Twitter**, **Cursor**, **Perplexity**, **Figma**, **Docker Hub** (`docker.com`), **HuggingFace**, **LinkedIn**, **Vercel** |
| [`lists/user-proxy-exclude.txt`](../lists/user-proxy-exclude.txt) | Исключения из `user-proxy` |

---

## 4. `user-direct` — клиентская маршрутизация (`direct`)

Собран на основе [`hydraponique/roscomvpn-routing`](https://github.com/hydraponique/roscomvpn-routing) (`roscomvpn-geosite` + `roscomvpn-geoip`). Предназначен для **клиентского `sing-box` (или роутера в РФ/РБ)**: отправляет локальный и чувствительный к пингу/гео трафик напрямую мимо зарубежного VPN.

| Категория | Источник | Зачем в `direct` |
| :--- | :--- | :--- |
| `whitelist` | `geosite` + `geoip` | Критические локальные сервисы (банки, Госуслуги, базовая инфраструктура) |
| `category-ru` | `geosite` | Общие российские домены и сервисы |
| `direct` | `geoip` | Агрегированные RU/BY IPv4-диапазоны (MaxMind + IPinfo + DB-IP), пулы VK/Yandex/CDNVideo и Apple Push CIDRs |
| `apple`, `microsoft`, `push` | `geosite` | Стабильная доставка пуш-уведомлений, экономия трафика на обновлениях |
| `pinterest` | `geosite` | Стабильная работа без рекламы |
| `steam`, `epicgames`, `riot`, `escapefromtarkov`, `faceit` | `geosite` | Низкий пинг, корректная работа античитов/гео-аккаунтов, загрузки игр не забивают VPN-канал |
| [`lists/user-direct-extra.txt`](../lists/user-direct-extra.txt) / [`-exclude.txt`](../lists/user-direct-exclude.txt) | Локально | Ваши доп. домены/CIDR и исключения |

> **Почему `twitch` не включён по умолчанию:** в `roscomvpn-routing` для отключения рекламы на Twitch и получения 1080p+ правило `twitch-ads.srs` (`proxy`) должно стоять **выше** `twitch.srs` (`direct`). Если хотите пускать видеопоток Twitch в `direct`, добавьте `twitch` в `config/routing.json` и поставьте на клиенте `twitch-ads.srs` выше `user-direct`.

> **Почему `category-ads` и `win-spy` не включены:** реклама и телеметрия полностью вынесены в DNS-списки `comfort` и `strict`, чтобы они не дублировались и управлялись раздельно по пользователям.

---

## 5. `server-block` — серверная защита VPS (`reject` / `drop`)

Предназначен для **серверного `sing-box` на зарубежном VPS**.

| Категория | Источник | Зачем блокировать на сервере |
| :--- | :--- | :--- |
| `private` | `geosite` + `geoip` | Запрещает VPN-клиентам обращаться к `127.0.0.1`, локальным портам (включая ваш DNS-резолвер) и RFC1918-сетям сервера |
| `torrent` | `geosite` | Блокирует торрент-трекеры и DHT (в паре с правилом `protocol: ["bittorrent"]` защищает VPS от DMCA-абуз) |
| [`lists/server-block-extra.txt`](../lists/server-block-extra.txt) / [`-exclude.txt`](../lists/server-block-exclude.txt) | Локально | Ваши доп. правила блокировки на сервере |

---

## 6. `server-warp` — выборочный Cloudflare WARP на зарубежном VPS

Предназначен **только** для сервисов, чувствительных к датацентровым IP (403, капчи, блокировка ASN) — при этом тяжёлые потоки (YouTube, Telegram, Instagram, Discord) **не попадают в WARP** и идут напрямую через быстрый канал VPS.

| Источник | Содержимое |
| :--- | :--- |
| `roscomvpn-geosite` | `category-geoblock-ru` (OpenAI/ChatGPT, Claude, Grok, Windsurf, Manus, Meta AI, ElevenLabs, Copilot, JetBrains, Adobe, Canva, Notion, DeepL, Netflix, Spotify, Tidal, Reddit, TikTok, ProtonMail, Tailscale, Xbox, 4PDA, Habr и др.) + `google-deepmind` (Gemini, AI Studio, NotebookLM, Jules, Labs, Antigravity) |
| [`lists/server-warp-extra.txt`](../lists/server-warp-extra.txt) | `cursor.com`, `cursor.sh`, `perplexity.ai`, `figma.com`, `linkedin.com`, `huggingface.co`, `docker.com`, `vercel.com` |
| [`lists/server-warp-exclude.txt`](../lists/server-warp-exclude.txt) | Домены, которые лучше пускать напрямую с IP VPS вместо WARP (например, если какой-то стриминг ругается на IP Cloudflare) |

---

## 7. Выходные форматы в ветке `dist`

| Файл | Списки | Содержимое и совместимость |
| :--- | :--- | :--- |
| `adblock.txt` | `comfort`, `strict` | Синтаксис AdBlock (`\|\|domain^`, `\|\|*.tld^$denyallow=...`, `@@\|\|allow^`). Лучший формат для **AdGuard Home**, **Pi-hole v6**, **Blocky** |
| `domains.txt` | все 6 | Плоский список чистых доменов (1 на строку). Для **SmartDNS**, **Technitium**, **dnsmasq** / скриптов роутеров |
| `hosts.txt` | `comfort`, `strict` | Классический `0.0.0.0 domain` для legacy-резолверов и ОС |
| `rpz.txt` | `comfort`, `strict` | Response Policy Zone (`CNAME .` + `CNAME rpz-passthru.` для allowlist и `$denyallow`). Для **Unbound**, **BIND9**, **Knot**, **PowerDNS** |
| `sing-box.srs` | все 6 | Бинарный rule-set (`version: 2`) для мгновенной загрузки в **sing-box** с минимальным расходом RAM |
| `sing-box.json` | все 6 | Читаемый JSON-исходник rule-set |
| `ip_cidr.txt` | `user-proxy`, `user-direct`, `server-block`, `server-warp` | Схлопнутые IPv4/IPv6 CIDR (1 на строку) для **MikroTik**, **OpenWrt (`nftset`)**, **Keenetic** |
| `MANIFEST.md` / `stats.json` | корень `dist` | Сводка с датой последнего обновления (UTC) и точным числом правил |
