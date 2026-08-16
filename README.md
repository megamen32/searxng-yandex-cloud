# searxng-yandex-cloud

> A drop-in SearXNG engine that talks to the official **Yandex Cloud Search API** so you can search the public web through SearXNG without scraping `yandex.com` or hitting captchas.

Yandex Cloud issues search keys as `AQVN...` strings. This plugin wraps the official REST endpoint `https://searchapi.api.cloud.yandex.net/v2/web/search` and renders the response (base64-encoded XML inside `rawData`) as SearXNG results.

## What you get

- One Python file: `searx/engines/ycl.py`.
- One settings block to append under `engines:`.
- The secret can stay out of `settings.yml` — pass it through `YANDEX_CLOUD_KEY` and let systemd's `EnvironmentFile=` do the wiring.
- No captcha path: SearXNG queries Yandex Cloud over HTTPS with a paid API key, not the public `yandex.com` search form.

## Install

1. Copy the plugin into your SearXNG source tree so it sits next to the upstream engines:

    ```bash
    sudo install -o searxng -g searxng -m 0664 \
        searx/engines/ycl.py \
        /usr/local/searxng/searxng-src/searx/engines/ycl.py
    ```

2. Drop the block from [`settings.yml.example`](settings.yml.example) into `/etc/searxng/settings.yml` under `engines:`. Set `folder_id` to your Yandex Cloud folder id and leave `api_key: ""` empty.

3. Put the key in `/etc/searxng/searxng.env` (mode `0600`, owner `root`) so systemd injects it into SearXNG:

    ```bash
    echo 'YANDEX_CLOUD_KEY=AQVN...' | sudo tee -a /etc/searxng/searxng.env >/dev/null
    sudo chmod 0600 /etc/searxng/searxng.env
    ```

4. Restart SearXNG and verify the engine registered:

    ```bash
    sudo systemctl restart searxng
    curl -sS 'http://127.0.0.1:18088/config' | grep -o '"name":"ycl"'
    ```

## Quick check

```bash
curl -sS 'http://127.0.0.1:18088/search?q=glm-5.3&format=json&engines=ycl'
```

The response should list results with `"engine": "ycl"`.

## Configuration reference

See [`settings.yml.example`](settings.yml.example) for the full block. The keys map directly onto Yandex Cloud Search's request schema (`query.*`, `sortSpec.*`, `groupSpec.*`, `maxPassages`, `l10n`, `folderId`, `responseFormat`).

| SearXNG key   | Yandex field                          |
| ------------- | ------------------------------------- |
| `api_key`     | `Authorization: Api-Key <key>`        |
| `folder_id`   | `folderId`                            |
| `search_type` | `query.searchType`                    |
| `family_mode` | `query.familyMode`                    |
| `sort_mode`   | `sortSpec.sortMode`                   |
| `group_mode`  | `groupSpec.groupMode`                 |
| `groups_on_page` | `groupSpec.groupsOnPage`            |
| `docs_in_group`  | `groupSpec.docsInGroup`             |
| `max_passages`   | `maxPassages`                      |
| `l10n`           | `l10n`                            |

## License

MIT. See [LICENSE](LICENSE).