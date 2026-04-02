import polars as pl
import subprocess
import os
import sys
from pathlib import Path

# ================== 配置区域 ==================
filtered_parquet = "product_industrial_design_filtered.parquet"   # 你的筛选文件
output_dir = "./output/diffusiondb_product_industrial"                   # 下载保存目录
unzip_after_download = False                                      # 是否自动解压
use_large = True                                                  # True 表示用 DiffusionDB Large（14M版本）

# 如果你用的是 Large 版本，把上面改成 True
# =============================================

# 1. 读取筛选后的 parquet，获取需要的所有 part_id
df = pl.read_parquet(filtered_parquet)

# 获取唯一的 part_id，并排序
part_ids = sorted(df["part_id"].unique().to_list())

if not part_ids:
    print("没有找到任何 part_id，请检查 parquet 文件")
    exit()

print(f"共需要下载 {len(part_ids)} 个 part（文件夹）")
print(f"part_id 范围: {min(part_ids)} ~ {max(part_ids)}")
print(f"总图像数量: {len(df)} 张")

# 2. 为了减少下载命令次数，把连续的 part_id 合并成 range 下载
def get_ranges(part_ids):
    ranges = []
    start = part_ids[0]
    prev = part_ids[0]
    
    for current in part_ids[1:]:
        if current != prev + 1:
            ranges.append((start, prev))
            start = current
        prev = current
    ranges.append((start, prev))
    return ranges

ranges = get_ranges(part_ids)

print(f"合并后实际需要执行 {len(ranges)} 次下载")

# 3. 执行下载
os.makedirs(output_dir, exist_ok=True)

for start, end in ranges:
    cmd = [
        sys.executable, "download.py",
        "-i", str(start),
        "-r", str(end),
        "-o", output_dir
    ]
    
    if unzip_after_download:
        cmd.append("-z")
    
    if use_large:
        cmd.append("-l")
    
    print(f"\n正在下载 part {start:06d} ~ {end:06d} ...")
    print("命令:", " ".join(cmd))
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("下载完成")
    except subprocess.CalledProcessError as e:
        print(f"下载失败: {e}")
        print(e.stderr)

print("\n所有需要的 part 下载完成！")
print(f"文件保存在: {Path(output_dir).absolute()}")