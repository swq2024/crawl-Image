import requests
from bs4 import BeautifulSoup
import pandas as pd
from fake_useragent import UserAgent
from concurrent.futures import ThreadPoolExecutor
import xlwt

BASE_URL = "https://movie.douban.com/top250"
MAX_THREADS = 5
TIMEOUT=8

def get_html(url):
    headers = {
        # User-Agent 随机化：防止被豆瓣反爬虫机制屏蔽
        "User-Agent": UserAgent().random,
    }
    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT)
        if response.status_code == 200:
            return response.text
        else:
            print("请求页面失败", response.status_code)
            return None
    except Exception as e:
        print("请求页面异常", str(e))
        return None

def parse_html(html):
    try:
        soup = BeautifulSoup(html, "html.parser")
        items = soup.find_all("div", class_="item")
        movies = []
        for item in items:
            title = item.find("span", class_="title").get_text()
            img = item.find("img")["src"]
            rating = item.find("span", class_="rating_num").get_text()
            quote_tag = item.find("p", class_="quote")
            quote = quote_tag.span.get_text() if quote_tag and quote_tag.span else ""
            movies.append({
                "title": title,
                "img": img + " ", 
                "rating": rating,
                "quote": quote
            })
        return movies
    except Exception as e:
        print("解析页面异常", str(e))
        return []

def save_to_csv(movies, filename="douban_top250_movies1.csv"):
    try:
        df = pd.DataFrame(movies)
        df.to_csv(filename, index=False, encoding="utf-8-sig")
    except Exception as e:
        print("保存CSV异常", str(e))

def save_to_xlsx(movies, filename="douban_top250_movies1.xls"):
    try:
        book = xlwt.Workbook(encoding="utf-8", style_compression=0) 
        sheet = book.add_sheet(filename, cell_overwrite_ok=True)
        headers = ["电影名称", "图片链接", "评分", "推荐语"]
        for col, header in enumerate(headers):
            sheet.write(0, col, header) # 写入表头
        for row, movie in enumerate(movies, start=1): # 从第二行开始写入数据
            sheet.write(row, 0, movie["title"])
            sheet.write(row, 1, movie["img"])
            sheet.write(row, 2, movie["rating"])
            sheet.write(row, 3, movie["quote"])
        book.save(filename)
    except Exception as e:
        print("保存Excel异常", str(e))

# def main():
#     all_movies = []
#     for i in range(10):  # 250 movies, 25 per page
#         url = f"{base_url}?start={i*25}&filter="
#         print(f"正在抓取第 {i+1} 页: {url}")
#         html = get_html(url)
#         if html:
#             movies = parse_html(html)
#             all_movies.extend(movies) # 合并结果
#     save_to_csv(all_movies)
#     print("数据已保存到 douban_top250_movies.csv")

def main():
    all_movies = []
    urls = [f"{BASE_URL}?start={i*25}&filter=" for i in range(10)]
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        results = executor.map(get_html, urls)
        for html in results:
            if html:
                movies = parse_html(html)
                all_movies.extend(movies)
    save_to_xlsx(all_movies)
    print("数据已保存到指定文件")

if __name__ == "__main__":
    main()