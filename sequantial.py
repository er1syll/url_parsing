import time
from pathlib import Path
import httpx


def load_urls(filepath: str | Path) -> list[str]:
    urls: list[str] = []
    for line in Path(filepath).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def fetch_sequential(urls: list[str], timeout: float = 10.0) -> tuple[int, int, float]:
    success = 0
    failed = 0
    start = time.perf_counter()

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in urls:
            try:
                response = client.get(url)
                if 200 <= response.status_code < 400:
                    success += 1
                else:
                    failed += 1
            except httpx.RequestError:
                failed += 1

    elapsed = time.perf_counter() - start
    return success, failed, elapsed


if __name__ == "__main__":
    urls_path = Path(__file__).with_name("urls.txt")
    urls = load_urls(urls_path)
    ok, err, duration = fetch_sequential(urls)
    print(f"Последовательно: успешно={ok}, ошибок={err}, время={duration:.2f} с")