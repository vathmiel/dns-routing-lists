# Архитектура пайплайна сборки

Проект разделяет **исходную конфигурацию** (ветка `main`) и **собранные артефакты** (orphan-ветка `dist`). Вся сборка детерминирована и выполняется одним скриптом [`scripts/build.sh`](../scripts/build.sh) — одинаково в GitHub Actions и локально.

---

## 1. Общая схема пайплайна

```mermaid
flowchart TD
    A["lists/*-allow.txt + HaGeZi Referral"] --> B["scripts/prepare_exclusions.py"]
    B --> C[".build/*-exclusions.generated.txt"]
    B --> D[".build/*-allow.clean.txt"]

    E["Upstream DNS Blocklists<br/>(OISD, HaGeZi, AdGuard)"] --> F["@adguard/hostlist-compiler v3"]
    C --> F
    F --> G["scripts/convert_dns.py<br/>(+ HaGeZi spam-tlds.txt для strict)"]
    D --> G
    G --> H["dist/comfort/* & dist/strict/*<br/>adblock, domains, hosts, rpz, sing-box.json"]
    H --> I["sing-box rule-set compile"]
    I --> J["dist/comfort/sing-box.srs<br/>dist/strict/sing-box.srs"]

    K["roscomvpn-geosite/*.srs<br/>roscomvpn-geoip/*.srs"] --> L["scripts/build_routing.py<br/>(decompile -> merge -> collapse)"]
    M["lists/*-extra.txt & *-exclude.txt"] --> L
    L --> N["dist/user-proxy, user-direct, server-block, server-warp<br/>sing-box.srs, sing-box.json, domains.txt, ip_cidr.txt"]

    J --> O["dist/MANIFEST.md & dist/stats.json"]
    N --> O
    O --> P["Orphan-ветка dist<br/>(1 коммит, force push)"]
```

---

## 2. Этапы сборки DNS-списков (`comfort` и `strict`)

### Шаг 1: Подготовка белых списков (`scripts/prepare_exclusions.py`)
* Пользователь хранит исключения в максимально простом виде — **один домен на строку** (`lists/comfort-allow.txt`, `lists/strict-allow.txt`), без возни с регулярками.
* Для `comfort` дополнительно подтягивается официальный `HaGeZi Referral Allowlist` (`adblock/whitelist-referral.txt`), чтобы у пользователей VPN не ломались партнёрские переходы, кэшбэк-сервисы и витрины.
* Скрипт генерирует два временных файла:
  * `.build/<profile>-exclusions.generated.txt` — точные regex-правила для `@adguard/hostlist-compiler`, отсекающие домен и все его поддомены ещё на этапе компиляции.
  * `.build/<profile>-allow.clean.txt` — чистый список доменов для финального этапа конвертации.

### Шаг 2: Компиляция и валидация (`@adguard/hostlist-compiler` v3)
* Перед компиляцией сборка скачивает удалённые списки в `.build/`. При временной сетевой ошибке или HTTP 503 повторяется только запрос к сбойному источнику (до трёх попыток). Если обязательный список блокировок или HaGeZi Referral Allowlist получить не удалось, сборка останавливается, а в `dist` остаётся предыдущая публикация.
* Объединяет апстримы и локальные `*-deny.txt` / `strict-ru-telemetry.txt`.
* Выполняет трансформации верхнего уровня: `RemoveComments` → `Validate` → `Deduplicate` → `Compress` → `TrimLines` → `RemoveEmptyLines`.
* **`Validate` критически важен для `AdGuard Russian Filter`:** отбрасывает косметические CSS-правила (`##`), URL-пути и браузерные модификаторы (`$domain=`, `$third-party`), оставляя только безопасные доменные правила уровня DNS.
* В `@adguard/hostlist-compiler` v3 трансформация `Validate` задаётся **только на верхнем уровне** конфига (дублирование на уровне отдельных источников запрещено самим компилятором).

### Шаг 3: Оптимизация, TLD и экспорт (`scripts/convert_dns.py`)
1. **Обработка `HaGeZi spam-tlds.txt` (для `strict`):**
   * `Validate` в `hostlist-compiler` намеренно вырезает блокировки целых TLD (Public Suffixes), чтобы защитить от случайной блокировки `.com` или `.ru`.
   * Поэтому `spam-tlds.txt` загружается отдельно в `convert_dns.py`, который парсит формат `||*.<tld>^` и сохраняет встроенные исключения `$denyallow=...` (например, `||*.army^$denyallow=phishing.army`).
   * Если какой-то домен из вашего allowlist находится в зоне из `spam-tlds`, такой TLD автоматически исключается из сплошной блокировки.
2. **Схлопывание поддоменов и зон:**
   * Если заблокирован `example.com`, все `*.example.com` удаляются — экономится память и ускоряется загрузка DNS-резолвера.
   * Если заблокирована спам-зона целиком (например, `.xyz`-подобная из `spam-tlds`), все отдельные домены внутри неё также удаляются из списка доменов (~280 000 записей экономии в `strict`).
3. **Защита от поломок в выходных форматах:**
   * В `adblock.txt` защитные домены из `allowlist` выписываются внизу в виде `@@||domain^`, а TLD сохраняют модификатор `$denyallow=...`.
   * В `rpz.txt` и домены из `allowlist`, и домены из `$denyallow` автоматически добавляются вверху зоны с политикой `CNAME rpz-passthru.`.
4. **Мультиформатный вывод:** генерируются `adblock.txt`, `domains.txt`, `hosts.txt`, `rpz.txt`, `sing-box.json` и бинарный `sing-box.srs`.

---

## 3. Этапы сборки списков маршрутизации (`user-proxy`, `user-direct`, `server-block`, `server-warp`)

Скрипт [`scripts/build_routing.py`](../scripts/build_routing.py) строит единые оптимизированные рулсеты из модульных `.srs`-файлов экосистемы [`hydraponique/roscomvpn-routing`](https://github.com/hydraponique/roscomvpn-routing):

1. **Скачивание с фолбэком:** пробует `cdn.jsdelivr.net`, затем `raw.githubusercontent.com`. При временной ошибке делает до трёх попыток на зеркало, при постоянной (например, HTTP 404) сразу переходит к следующему.
2. **Декомпиляция и слияние:** вызывает `sing-box rule-set decompile`, рекурсивно извлекает `domain`, `domain_suffix`, `domain_keyword`, `domain_regex`, `ip_cidr`.
3. **Применение локальных правок:** добавляет записи из `lists/*-extra.txt` и вычитает `lists/*-exclude.txt`.
4. **Сжатие:**
   * Удаляет избыточные поддомены внутри `domain_suffix` и точные `domain`, уже покрытые `domain_suffix`.
   * Схлопывает пересекающиеся и смежные IPv4/IPv6-подсети через `ipaddress.collapse_addresses`.
5. **Гарантия логического `OR` в `sing-box`:**
   * В headless rule-set `sing-box` разные поля внутри одного объекта правила объединяются по **AND**.
   * Поэтому скрипт кладёт каждый непустой тип поля (`domain`, `domain_suffix`, `domain_keyword`, `domain_regex`, `ip_cidr`) в **отдельный объект** массива `rules`, что гарантирует корректное логическое **OR** во всех версиях `sing-box` (`version: 2`).
6. **Компиляция:** вызывает `sing-box rule-set compile` и дополнительно сохраняет плоские `domains.txt` и `ip_cidr.txt` для роутеров.

---

## 4. Публикация в orphan-ветку `dist`

В [`.github/workflows/build.yml`](../.github/workflows/build.yml) папка `dist/` **не коммитится в `main`**. Вместо этого создаётся временный Git-репозиторий с одной-единственной orphan-веткой `dist` и выполняется `git push --force origin dist`:

* Ветка `main` хранит только исходные конфиги, списки и скрипты.
* Ветка `dist` всегда состоит ровно из **1 коммита** с актуальными артефактами — бинарные `.srs` и мегабайтные текстовые файлы никогда не раздувают историю `.git`.
* Сборка запускается:
  * по расписанию `0 */6 * * *` (каждые 6 часов: `00:00`, `06:00`, `12:00`, `18:00` UTC);
  * автоматически при пуше изменений в `config/**`, `lists/**`, `scripts/**`, `package.json` или workflow;
  * вручную через `Actions → Run workflow` (`workflow_dispatch`).
