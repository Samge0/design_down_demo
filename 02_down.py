import polars as pl
import subprocess
import os
import sys
import re
import zipfile
from pathlib import Path

# ================== 配置区域 ==================
filtered_parquet = "product_industrial_design_filtered.parquet"   # 你的筛选文件
output_dir = "./output/diffusiondb_product_industrial"                   # 下载保存目录
unzip_after_download = False                                      # 是否自动解压
use_large = True                                                  # True 表示用 DiffusionDB Large（14M版本）

# 如果你用的是 Large 版本，把上面改成 True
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

# 3. 检查已存在的文件（并验证完整性）
output_path = Path(output_dir)
existing_parts = set()      # 完整的文件
corrupted_parts = set()     # 损坏的文件
corrupted_files = []        # 损坏的文件路径列表

if output_path.exists():
    for zip_file in output_path.glob("part-*.zip"):
        m = re.search(r"part-(\d+)", zip_file.name)
        if m:
            part_id = int(m.group(1))
            if check_zip完整性(zip_file):
                existing_parts.add(part_id)
            else:
                corrupted_parts.add(part_id)
                corrupted_files.append(zip_file)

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

total_ranges = len(ranges)
for idx, (start, end) in enumerate(ranges, 1):
    # 检查这个 range 中的所有 part 是否都已存在且完整
    range_parts = set(range(start, end + 1))
    # 从现有文件中排除损坏的
    valid_parts = existing_parts - corrupted_parts

    if range_parts.issubset(valid_parts):
        print(f"\n[{idx}/{total_ranges}] part {start:06d} ~ {end:06d} 已存在且完整，跳过")
        skipped_count += len(range_parts)
        success_parts.update(range_parts)
        continue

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

    print(f"\n[{idx}/{total_ranges}] 正在下载 part {start:06d} ~ {end:06d} ...")

    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"✓ 下载成功")
        # 下载成功后验证文件完整性
        newly_downloaded = []
        for part_id in range_parts:
            zip_file = output_path / f"part-{part_id:06d}.zip"
            if zip_file.exists():
                if check_zip完整性(zip_file):
                    success_parts.add(part_id)
                    newly_downloaded.append(part_id)
                else:
                    print(f"  ⚠ part-{part_id:06d}.zip 下载后验证失败")
        if newly_downloaded:
            print(f"  验证通过: {len(newly_downloaded)} 个文件")
    except subprocess.CalledProcessError as e:
        print(f"✗ 下载失败")
        # 记录失败的 range
        failed_parts.append((start, end, str(e)))
        if e.stderr:
            print(f"  错误信息: {e.stderr[-200:]}")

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
