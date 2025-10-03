import re
import os
import time
import random
import requests
import traceback
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
from concurrent.futures import ThreadPoolExecutor, as_completed

TIMEOUT = 8 # 请求超时时间（秒）
MAX_THREADS = 5 # 并发下载线程数（控制速度，避免请求过于密集）
BASE_DELAY = 0.5 # 基础延迟（秒）
SAVE_ROOT = "images1" # 图片保存根目录
BASE_URL = "https://www.ghibli.jp/works/" # 作品列表URL
WORK_URL = "https://www.ghibli.jp/works/{work_id}/#frame" # 作品静止画URL格式

def init_environment():
    if not os.path.exists(SAVE_ROOT):
        os.makedirs(SAVE_ROOT)
        print(f"✅ 创建根目录：{os.path.abspath(SAVE_ROOT)}")
    else:
        print(f"ℹ️  根目录已存在：{os.path.abspath(SAVE_ROOT)}")
    return UserAgent()

def generate_headers(ua):
    return {
        "User-Agent": ua.random,
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
        "Referer": BASE_URL
    }

def get_page_content():
    headers = generate_headers(UserAgent())
    try:
        response = requests.get(BASE_URL, headers=headers, timeout=TIMEOUT)
        response.encoding = response.apparent_encoding
        if response.status_code == 200:
            html = response.text
            return html
        else:
            print("请求页面失败", response.status_code)
            return []
    except Exception as e:
        print("获取作品列表异常", str(e))
        return []
    
def parse_work_list(html):
    try:
        # 使用正则表达式提取所有<a href="#xxx">名称</a>标签
        pattern = re.compile(r'<a\s+href="(#([a-z0-9\-_]+))">([^<]+)</a>')
        matches = pattern.findall(html)
        # matches: [('#kimitachi', 'kimitachi', '君たちはどう生きるか'), ...]
        work_list = [{"work_id": m[0], "name": m[2]} for m in matches]
        return work_list
    except Exception as e:
        print("解析作品列表异常", str(e))
        return []

def generate_work_id_mapping(work_list):
    """生成作品ID映射字典"""
    return [
        {
            "name": work["name"],
            "id": work["work_id"]
        }
        for work in work_list
    ]

def generate_image_urls(work_id):
    img_urls = []
    try:
        response = requests.get(
            WORK_URL.format(work_id=work_id),
            headers=generate_headers(UserAgent()),
            timeout=TIMEOUT
        )
        response.encoding = response.apparent_encoding
        if response.status_code == 200:
            html = response.text
            soup = BeautifulSoup(html, "html.parser")
            items = soup.find_all("figure")
            for item in items:
                img_tag = item.find("a")
                if img_tag and 'href' in img_tag.attrs:
                    img_url = img_tag['href']
                    img_urls.append(img_url)
            return img_urls
    except Exception as e:
        print("获取作品页面异常", str(e))
        return []

def download_single_image(img_url, save_dir, headers):
    """下载单张图片的函数（供多线程调用）"""
    try:
        # 轻微随机延迟，避免同时发起请求
        time.sleep(random.uniform(0, BASE_DELAY))
        
        filename = os.path.basename(img_url) # 从URL中提取文件名
        save_path = os.path.join(save_dir, filename) # 将目录和文件名合成一个路径
        
        # 跳过已存在的有效图片
        if os.path.exists(save_path) and os.path.getsize(save_path) > 1024:
            return (True, filename, "已存在")
        
        # 下载图片
        response = requests.get(
            img_url,
            headers=headers,
            timeout=TIMEOUT,
            stream=True # 重要：使用stream模式
        )
        
        if response.status_code == 200 and len(response.content) > 1024:
            with open(save_path, "wb") as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            return (True, filename, "下载成功")
        else:
            # 清理无效文件
            if os.path.exists(save_path):
                os.remove(save_path)
            return (False, filename, f"状态码：{response.status_code}")
    
    except Exception as e:
        return (False, filename, f"错误：{str(e)[:20]}")
    
def batch_download(work, image_urls, headers):
    """批量下载单个作品的所有图片（多线程）"""
    # 创建作品目录
    dir_name = re.sub(r'[\/:*?"<>|]', "-", work["name"]) # 替换非法字符
    work_dir = os.path.join(SAVE_ROOT, dir_name) # 将目录和文件名合成一个路径
    if not os.path.exists(work_dir):
        os.makedirs(work_dir)
    
    print(f"\n🚀 开始下载《{work['name']}》（共{len(image_urls)}张）")
    success_count = 0
    fail_count = 0
    
    # 使用线程池并发下载
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        # 提交所有下载任务
        futures = [
            executor.submit(download_single_image, url, work_dir, headers)
            for url in image_urls
        ]

        # 处理下载结果
        for future in as_completed(futures):
            result = future.result() # (True/False, filename, message)
            if result[0]:
                success_count += 1
                # 每成功5张显示一次进度
                if success_count % 5 == 0 or success_count == len(image_urls):
                    print(f"已成功下载 {success_count}/{len(image_urls)} 张")
            else:
                fail_count += 1
    print(f"📊 《{work['name']}》下载完成：成功{success_count}张，失败{fail_count}张")
    return success_count, fail_count

def main():
    print("="*60)
    print("🎬 吉卜力工作室静止画爬虫")
    print("="*60)

    # 初始化环境
    ua = init_environment()
    headers = generate_headers(ua)

    # 获取作品id mapping
    html = get_page_content()
    work_list = parse_work_list(html)
    work_id_mapping = generate_work_id_mapping(work_list)

    # 总统计
    total_success = 0
    total_fail = 0

    # 逐个作品下载
    for idx, work in enumerate(work_id_mapping, 1):
        print(f"\n===== 作品 {idx}/{len(work_list)} =====")
        # print(work["id"][1:])
        # 生成所有图片URL
        image_urls = generate_image_urls(work["id"][1:]) # 去掉前面的#
        print(f"🔗 在{work["name"]}页面共找到 {len(image_urls)} 张图片")
        # 批量下载
        success, fail = batch_download(work, image_urls, headers)
        total_success += success
        total_fail += fail

    print("\n" + "="*60)
    print("🎉 全部下载完成！")
    print(f"📊 总统计：成功{total_success}张，失败{total_fail}张")
    print(f"📌 图片保存位置：{os.path.abspath(SAVE_ROOT)}")
    print("="*60)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n🔴 程序被手动终止")
    except Exception as e:
        print(f"\n🔴 程序错误：{str(e)}")
        traceback.print_exc()