import polars as pl
import subprocess
import os
import sys
import re
import zipfile
import time
from pathlib import Path

# ================== 配置区域 ==================
filtered_parquet = "product_industrial_design_filtered.parquet"   # 你的筛选文件
output_dir = "./output/diffusiondb_product_industrial"                   # 下载保存目录
unzip_after_download = False                                      # 是否自动解压
use_large = True                                                  # True 表示用 DiffusionDB Large（14M版本）
max_retries = 5                                                   # 最大重试次数
initial_retry_delay = 5                                          # 初始重试延迟（秒）
# =============================================

def check_zip完整性(zip_path: Path) -> bool:
    """检查 zip 文件是否完整（不损坏）"""
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            # 尝试读取文件目录，如果文件损坏会抛出异常
            zf.testzip()  # 测试 zip 文件完整性
        return True
    except (zipfile.BadZipFile, zipfile.LargeZipFile):
        return False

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
print(f"正在检查当前存在的zip文件的完整性并启动下载，请稍后...")

# 2. 找出需要下载的 parts（排除已存在且完整的）
parts_to_download = []

# 3. 检查已存在的文件（并验证完整性）
output_path = Path(output_dir)
cache_file = Path("./output/check_success.txt")
existing_parts = set()      # 完整的文件
corrupted_parts = set()     # 损坏的文件
corrupted_files = []        # 损坏的文件路径列表

# 从缓存文件加载已知的完整 parts
cached_parts = set()
if cache_file.exists():
    with open(cache_file, 'r') as f:
        cached_parts = set(int(line.strip()) for line in f if line.strip().isdigit())
    print(f"从缓存加载了 {len(cached_parts)} 个已验证的完整文件")

if output_path.exists():
    zip_files = list(output_path.glob("part-*.zip"))

    # 过滤出需要检查的文件（不在缓存中的）
    files_to_check = []
    skipped_from_cache = 0

    for zip_file in zip_files:
        m = re.search(r"part-(\d+)", zip_file.name)
        if m:
            part_id = int(m.group(1))
            # 如果在缓存中，直接添加到 existing_parts，跳过检查
            if part_id in cached_parts:
                existing_parts.add(part_id)
                skipped_from_cache += 1
                continue
            files_to_check.append((part_id, zip_file))

    print(f"正在检查 {len(files_to_check)} 个 zip 文件的完整性... (跳过缓存中的 {skipped_from_cache} 个)")
    print(f"（提示：如果需要每次启动都检查所有zip文件，请手动删除 ./output/check_success.txt 这个缓存文件）")

    for i, (part_id, zip_file) in enumerate(files_to_check, 1):
        print(f"\r  [{i}/{len(files_to_check)}] 检查 part-{part_id:06d}...", end="", flush=True)
        if check_zip完整性(zip_file):
            existing_parts.add(part_id)
        else:
            print(f" 损坏")
            corrupted_parts.add(part_id)
            corrupted_files.append(zip_file)

    print(f"\r  完成: {len(existing_parts)} 个完整, {len(corrupted_parts)} 个损坏")

    # 保存完整的 part_id 到缓存文件
    os.makedirs("./output", exist_ok=True)
    with open(cache_file, 'w') as f:
        for part_id in sorted(existing_parts):
            f.write(f"{part_id}\n")
    print(f"已缓存 {len(existing_parts)} 个完整文件到 {cache_file}")

if existing_parts:
    print(f"\n✓ 发现完整文件 {len(existing_parts)} 个")
    downloaded_images = df.filter(pl.col("part_id").is_in(existing_parts))
    print(f"  包含 {len(downloaded_images)} 张图像")

if corrupted_parts:
    print(f"\n✗ 发现损坏文件 {len(corrupted_parts)} 个，将重新下载")
    print(f"  损坏的 part_id: {sorted(corrupted_parts)[:10]}")
    if len(corrupted_parts) > 10:
        print(f"  ... 还有 {len(corrupted_parts) - 10} 个")

# 4. 执行下载
os.makedirs(output_dir, exist_ok=True)

# 统计信息
success_parts = set()
failed_parts = []
skipped_count = 0
deleted_corrupted = 0

# 删除损坏的文件
for cf in corrupted_files:
    try:
        cf.unlink()
        deleted_corrupted += 1
    except Exception as e:
        print(f"警告：无法删除损坏文件 {cf.name}: {e}")

if deleted_corrupted > 0:
    print(f"\n已删除 {deleted_corrupted} 个损坏文件")

# 从现有文件中排除损坏的
valid_parts = existing_parts - corrupted_parts

# 遍历每个 part，如果已存在则跳过
for part_id in part_ids:
    if part_id in valid_parts:
        skipped_count += 1
        success_parts.add(part_id)
        continue

    # 需要下载这个 part
    parts_to_download.append(part_id)

total_parts = len(part_ids)
to_download_count = len(parts_to_download)

print(f"\n需要下载: {to_download_count} 个，跳过已存在: {skipped_count} 个")

def download_with_retry(part_id: int, max_retries: int = max_retries, initial_delay: int = initial_retry_delay) -> bool:
    """
    带指数退避重试的下载函数

    返回: True 表示成功，False 表示失败
    """
    zip_file = output_path / f"part-{part_id:06d}.zip"

    for attempt in range(max_retries):
        cmd = [
            sys.executable, "download.py",
            "-i", str(part_id),
            "-o", output_dir
        ]

        if unzip_after_download:
            cmd.append("-z")

        if use_large:
            cmd.append("-l")

        try:
            # 如果文件已存在但可能不完整，先删除
            if zip_file.exists():
                try:
                    zip_file.unlink()
                except Exception:
                    pass

            result = subprocess.run(cmd, check=True, capture_output=True, text=True)

            # 验证下载的文件
            if zip_file.exists() and check_zip完整性(zip_file):
                return True
            else:
                # 文件不完整，删除后重试
                if zip_file.exists():
                    try:
                        zip_file.unlink()
                    except Exception:
                        pass
                if attempt < max_retries - 1:
                    delay = initial_delay * (2 ** attempt)  # 指数退避
                    time.sleep(delay)

        except (subprocess.CalledProcessError, Exception) as e:
            if attempt < max_retries - 1:
                delay = initial_delay * (2 ** attempt)  # 指数退避
                time.sleep(delay)

    return False

for idx, part_id in enumerate(parts_to_download, 1):
    print(f"\r[{idx}/{to_download_count}] 正在下载 part-{part_id:06d}...", end="", flush=True)
    success = download_with_retry(part_id)

    if success:
        success_parts.add(part_id)
        print(f" ✓")
    else:
        failed_parts.append(part_id)
        print(f" ✗ 重试 {max_retries} 次后仍失败")

# 5. 汇总统计
print("\n" + "=" * 50)
print("下载汇总统计")
print("=" * 50)

# 统计实际成功下载的 part 数（包括之前已存在的）
actual_success = len(success_parts)
actual_failed = len(part_ids) - actual_success

print(f"✓ 成功: {actual_success} 个 part (新下载 {actual_success - skipped_count} 个, 跳过已存在 {skipped_count} 个)")
if deleted_corrupted > 0:
    print(f"  重新下载: {deleted_corrupted} 个损坏文件")
print(f"✗ 失败: {actual_failed} 个 part")
print(f"📊 总计: {len(part_ids)} 个 part")

# 计算对应的图像数量
success_images = df.filter(pl.col("part_id").is_in(success_parts))
failed_parts_list = sorted(set(part_ids) - success_parts)
failed_images = df.filter(pl.col("part_id").is_in(failed_parts_list))

print(f"\n图像统计:")
print(f"  ✓ 已获取: {len(success_images)} 张")
print(f"  ✗ 缺失: {len(failed_images)} 张")
print(f"  📊 总计: {len(df)} 张")

# 显示失败的 part（如果有）
if failed_parts_list:
    print(f"\n缺失的 part_id (前20个): {failed_parts_list[:20]}")
    if len(failed_parts_list) > 20:
        print(f"  ... 还有 {len(failed_parts_list) - 20} 个")

print(f"\n文件保存在: {Path(output_dir).absolute()}")
