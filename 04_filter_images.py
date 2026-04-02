import polars as pl
from pathlib import Path
import shutil
import json

# ================== 配置区域 ==================
filtered_parquet = "./product_industrial_design_filtered.parquet"
images_dir = "./output/diffusiondb_product_industrial_unzip"  # 解压后的图像目录
final_output = "./output/final_filtered_images"         # 最终筛选结果保存目录
export_metadata = True                     # 是否导出汇总的 metadata.json
export_individual_json = True              # 是否为每张图生成同名的 .json 文件

# 扩展名映射：处理元数据格式与实际文件格式不匹配的情况
# DiffusionDB Large: 元数据是 .webp，实际文件是 .png
extension_map = {
    ".webp": ".png",  # 将 .webp 映射到 .png
}
# =============================================

print("正在读取筛选后的元数据...")
df = pl.read_parquet(filtered_parquet)

# 获取需要保留的图像文件名列表
# 注意：DiffusionDB Large 的元数据中 image_name 是 .webp，但实际文件是 .png
original_image_names = set(df["image_name"].to_list())

# 构建扩展名映射后的文件名集合
image_names = set()
for name in original_image_names:
    image_names.add(name)  # 保留原始名称
    # 添加扩展名映射后的名称
    stem = Path(name).stem
    for old_ext, new_ext in extension_map.items():
        if name.endswith(old_ext):
            mapped_name = stem + new_ext
            image_names.add(mapped_name)
            break

# 构建 image_name 到元数据的映射（保留所有字段）
metadata_map = {}
for row in df.iter_rows(named=True):
    image_name = row["image_name"]
    # 复制所有字段，排除 image_name 本身（作为 key）
    metadata = {}
    for key, value in row.items():
        if key != "image_name":
            # 转换无法序列化的类型（如 datetime）
            if hasattr(value, 'isoformat'):  # datetime 类型
                metadata[key] = value.isoformat()
            else:
                metadata[key] = value
    metadata_map[image_name] = metadata

print(f"需要保留 {len(original_image_names)} 张图像")

# 创建输出目录
Path(final_output).mkdir(exist_ok=True)

# 遍历解压后的图像目录，复制匹配的图像
images_path = Path(images_dir)
copied_count = 0
skipped_count = 0

print(f"正在扫描 {images_path} ...")

# 检查目录结构：如果有子目录则按子目录扫描，否则直接扫描
has_subdirs = any(f.is_dir() for f in images_path.iterdir())

if has_subdirs:
    # 按子目录结构扫描：images_dir/part-000001/xxx.jpg
    for part_folder in images_path.iterdir():
        if not part_folder.is_dir():
            continue

        print(f"  处理 {part_folder.name} ...")

        for image_file in part_folder.iterdir():
            if image_file.suffix.lower() not in [".jpg", ".jpeg", ".png", ".webp"]:
                continue

            # 检查文件名是否在筛选列表中（包括扩展名映射）
            if image_file.name in image_names:
                # 保持原有的目录结构
                dest_dir = Path(final_output) / part_folder.name
                dest_dir.mkdir(exist_ok=True)
                shutil.copy2(image_file, dest_dir / image_file.name)
                copied_count += 1

                # 生成单张图的 json 文件（使用原始的 image_name 作为 key）
                # 需要找到对应的原始文件名
                original_key = None
                if image_file.name in metadata_map:
                    original_key = image_file.name
                else:
                    # 尝试反向映射扩展名
                    stem = image_file.stem
                    for old_ext, new_ext in extension_map.items():
                        mapped_name = stem + old_ext
                        if mapped_name in metadata_map:
                            original_key = mapped_name
                            break

                if export_individual_json and original_key:
                    json_file = Path(dest_dir) / f"{image_file.stem}.json"
                    with open(json_file, 'w', encoding='utf-8') as f:
                        json.dump(metadata_map[original_key], f, ensure_ascii=False, indent=2)

                if copied_count % 100 == 0:
                    print(f"    已复制 {copied_count} 张图像...")
            else:
                skipped_count += 1
else:
    # 扁平结构：images_dir/xxx.jpg
    print("  检测到扁平目录结构，直接扫描...")

    for image_file in images_path.iterdir():
        if image_file.suffix.lower() not in [".jpg", ".jpeg", ".png", ".webp"]:
            continue

        # 检查文件名是否在筛选列表中（包括扩展名映射）
        if image_file.name in image_names:
            shutil.copy2(image_file, Path(final_output) / image_file.name)
            copied_count += 1

            # 生成单张图的 json 文件（使用原始的 image_name 作为 key）
            original_key = None
            if image_file.name in metadata_map:
                original_key = image_file.name
            else:
                # 尝试反向映射扩展名
                stem = image_file.stem
                for old_ext, new_ext in extension_map.items():
                    mapped_name = stem + old_ext
                    if mapped_name in metadata_map:
                        original_key = mapped_name
                        break

            if export_individual_json and original_key:
                json_file = Path(final_output) / f"{image_file.stem}.json"
                with open(json_file, 'w', encoding='utf-8') as f:
                    json.dump(metadata_map[original_key], f, ensure_ascii=False, indent=2)

            if copied_count % 100 == 0:
                print(f"    已复制 {copied_count} 张图像...")
        else:
            skipped_count += 1

print(f"\n完成！")
print(f"复制了 {copied_count} 张符合条件的图像")
print(f"跳过了 {skipped_count} 张不符合条件的图像")
print(f"最终图像保存在: {Path(final_output).absolute()}")

# 导出元数据为 json 文件
if export_metadata:
    metadata_file = Path(final_output) / "metadata.json"
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(metadata_map, f, ensure_ascii=False, indent=2)
    print(f"元数据已导出到: {metadata_file.absolute()}")
