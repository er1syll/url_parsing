import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def fetch_one(client: httpx.Client, url: str) -> bool:
    try:
        response = client.get(url)
        return 200 <= response.status_code < 400
    except httpx.RequestError:
        return False


def fetch_sequential(urls: list[str], timeout: float = 10.0) -> tuple[int, int, float]:
    success = 0
    failed = 0
    start = time.perf_counter()

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in urls:
            if fetch_one(client, url):
                success += 1
            else:
                failed += 1

    elapsed = time.perf_counter() - start
    return success, failed, elapsed


def fetch_threaded(
    urls: list[str],
    max_workers: int = 10,
    timeout: float = 10.0,
) -> tuple[int, int, float]:
    success = 0
    failed = 0
    start = time.perf_counter()

    limits = httpx.Limits(
        max_connections=max_workers,
        max_keepalive_connections=max_workers,
    )
    with httpx.Client(timeout=timeout, follow_redirects=True, limits=limits) as client:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(fetch_one, client, url) for url in urls]
            for future in as_completed(futures):
                if future.result():
                    success += 1
                else:
                    failed += 1

    elapsed = time.perf_counter() - start
    return success, failed, elapsed

async def fetch_one_async(
    client: httpx.AsyncClient,
    url: str,
    semaphore: asyncio.Semaphore,
) -> bool:
    async with semaphore:
        try:
            response = await client.get(url)
            return 200 <= response.status_code < 400
        except httpx.RequestError:
            return False

async def fetch_async(
        urls:list[str],
        max_concurrent:int = 10,
        timeout:float = 10.0,
) -> tuple[int, int, float]:
    start = time.perf_counter()
    semaphore = asyncio.Semaphore(max_concurrent)
    limits = httpx.Limits(
        max_connections=max_concurrent,
        max_keepalive_connections=max_concurrent,
    )

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        limits=limits,
    ) as client:
        tasks = []
        for url in urls:
            tasks.append(fetch_one_async(client, url, semaphore))
        results = await asyncio.gather(*tasks)

    success = sum(1 for ok in results if ok)
    failed = len(results) - success
    elapsed = time.perf_counter() - start
    return success, failed, elapsed




if __name__ == "__main__":
    urls_path = Path(__file__).with_name("urls.txt")
    urls = load_urls(urls_path)

    ok_seq, err_seq, dur_seq = fetch_sequential(urls)
    print(f"Последовательно: успешно={ok_seq}, ошибок={err_seq}, время={dur_seq:.2f} с")

    ok_thr, err_thr, dur_thr = fetch_threaded(urls)
    print(f"Потоки:          успешно={ok_thr}, ошибок={err_thr}, время={dur_thr:.2f} с")

    ok_async, err_async, dur_async = asyncio.run(fetch_async(urls))
    print(f"Asyncio:         успешно={ok_async}, ошибок={err_async}, время={dur_async:.2f} с")