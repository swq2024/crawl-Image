import requests
import os
import time
import random
import re
from fake_useragent import UserAgent
from concurrent.futures import ThreadPoolExecutor, as_completed

# -------------------------- 核心配置 --------------------------
BASE_URL = "https://www.ghibli.jp/works"
SAVE_ROOT = "images"
# 图片URL格式
IMAGE_URL_PATTERN = "https://www.ghibli.jp/gallery/{work_id}{img_num}.jpg"
# 作品ID与名称映射表
WORK_ID_MAPPING = {
    "君たちはどう生きるか": "kimitachi",
    "アーヤと魔女": "aya",
    "レッドタートル ある島の物語": "redturtle",
    "思い出のマーニー": "marnie",
    "かぐや姫の物語": "kaguyahime",
    "風立ちぬ": "kazetachinu",
    "コクリコ坂から": "kokurikozaka",
    "借りぐらしのアリエッティ": "karigurashi",
    "崖の上のポニョ": "ponyo",
    "ゲド戦記": "ged",
    "ハウルの動く城": "howl",
    "猫の恩返し": "baron",
    "千と千尋の神隠し": "chihiro",
    "ホーホケキョ となりの山田くん": "yamada",
    "もののけ姫": "mononoke",
    "耳をすませば": "mimi",
    "平成狸合戦ぽんぽこ": "tanuki",
    "海がきこえる": "umi",
    "紅の豚": "porco",
    "おもひでぽろぽろ": "omoide",
    "魔女の宅急便": "majo",
    "となりのトトロ": "totoro",
    "火垂るの墓": "hotarunohaka",
    "天空の城ラピュタ": "laputa",
    "風の谷のナウシカ": "nausicaa",
    "On Your Mark": "onyourmark",
    "ギブリーズ episode2": "ghiblies"
}
# 图片序号范围（根据官网实际数量设置）
IMG_NUM_RANGE = (1, 50)
# 并发下载线程数（控制速度，避免请求过于密集）  
MAX_THREADS = 5
# 基础延迟（秒）
BASE_DELAY = 0.5
# 超时时间（秒）
TIMEOUT = 8

# -------------------------- 工具函数 --------------------------
def init_environment():
    if not os.path.exists(SAVE_ROOT):
        os.makedirs(SAVE_ROOT)
        print(f"✅ 创建根目录：{os.path.abspath(SAVE_ROOT)}")
    else:
        print(f"ℹ️  根目录已存在：{os.path.abspath(SAVE_ROOT)}")
    return UserAgent()

def get_headers(ua):
    return {
        "User-Agent": ua.random,
        "Accept": "image/avif,image/webp,image/apng,image/jpeg,*/*;q=0.8",
        "Referer": "https://www.ghibli.jp/works/",
    }

def generate_image_urls(work_id):
    urls = []
    for num in range(IMG_NUM_RANGE[0], IMG_NUM_RANGE[1] + 1):
        img_num = f"{num:03d}"  # 生成001-050格式序号
        urls.append(IMAGE_URL_PATTERN.format(work_id=work_id, img_num=img_num))
    return urls

def extract_work_list():
    """提取作品列表（带年份）"""
    year_map = {
        "君たちはどう生きるか": "2023", "アーヤと魔女": "2020", "レッドタートル ある島の物語": "2016",
        "思い出のマーニー": "2014", "かぐや姫の物語": "2013", "風立ちぬ": "2013",
        "コクリコ坂から": "2011", "借りぐらしのアリエッティ": "2010", "崖の上のポニョ": "2008",
        "ゲド戦記": "2006", "ハウルの動く城": "2004", "猫の恩返し": "2002",
        "千と千尋の神隠し": "2001", "ホーホケキョ となりの山田くん": "1999", "もののけ姫": "1997",
        "耳をすませば": "1995", "平成狸合戦ぽんぽこ": "1994", "海がきこえる": "1993",
        "紅の豚": "1992", "おもひでぽろぽろ": "1991", "魔女の宅急便": "1989",
        "となりのトトロ": "1988", "火垂るの墓": "1988", "天空の城ラピュタ": "1986",
        "風の谷のナウシカ": "1984", "On Your Mark": "1995", "ギブリーズ episode2": "2002"
    }
    return [
        {
            "name": f"{name}（{year_map[name]}）",
            "id": work_id
        } 
        for name, work_id in WORK_ID_MAPPING.items()
    ]

def download_single_image(img_url, save_dir, headers):
    """下载单张图片的函数（供多线程调用）"""
    try:
        # 轻微随机延迟，避免同时发起请求
        time.sleep(random.uniform(0, BASE_DELAY))
        
        filename = os.path.basename(img_url)
        save_path = os.path.join(save_dir, filename)
        
        # 跳过已存在的有效图片
        if os.path.exists(save_path) and os.path.getsize(save_path) > 1024:
            return (True, filename, "已存在")
        
        # 下载图片
        response = requests.get(
            img_url,
            headers=headers,
            timeout=TIMEOUT,
            stream=True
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
    work_dir = os.path.join(SAVE_ROOT, dir_name)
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
            result = future.result()
            if result[0]:
                success_count += 1
                # 每成功5张显示一次进度
                if success_count % 5 == 0:
                    print(f"   已完成 {success_count}/{len(image_urls)} 张")
            else:
                fail_count += 1
    
    print(f"📊 《{work['name']}》下载完成：成功{success_count}张，失败{fail_count}张")
    return success_count, fail_count

# -------------------------- 主程序 --------------------------
def main():
    print("="*60)
    print("🎬 吉卜力工作室静止画爬虫")
    print("="*60)
    
    # 初始化
    ua = init_environment()
    headers = get_headers(ua)
    
    # 获取作品列表
    work_list = extract_work_list()
    print(f"📋 共加载 {len(work_list)} 部作品")
    
    # 总统计
    total_success = 0
    total_fail = 0
    
    # 逐个作品下载
    for idx, work in enumerate(work_list, 1):
        print(f"\n===== 作品 {idx}/{len(work_list)} =====")
        # 生成所有图片URL
        image_urls = generate_image_urls(work["id"])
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