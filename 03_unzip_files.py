import zipfile
import os
from pathlib import Path
from alive_progress import alive_bar

# ================== 配置区域 ==================
zip_dir = "./output/diffusiondb_product_industrial"    # zip 文件所在目录
output_dir = "./output/diffusiondb_product_industrial_unzip"  # 解压输出目录（可以和 zip 同目录）
skip_existing = True                     # 跳过已存在的文件（避免重复解压）
delete_zips_after_extract = False        # 解压后是否删除原始 zip 文件
# =============================================

def extract_all_zips():
    """解压指定目录下的所有 zip 文件"""

    zip_path = Path(zip_dir)
    output_path = Path(output_dir)

    if not zip_path.exists():
        print(f"错误：目录不存在 - {zip_path}")
        return

    # 获取所有 zip 文件
    zip_files = list(zip_path.glob("*.zip"))

    if not zip_files:
        print(f"在 {zip_path} 中没有找到 zip 文件")
        return

    print(f"找到 {len(zip_files)} 个 zip 文件")
    print(f"解压到: {output_path.absolute()}")

    # 创建输出目录
    output_path.mkdir(exist_ok=True)

    # 解压所有文件
    with alive_bar(len(zip_files), title="解压中") as bar:
        for zip_file in zip_files:
            print(f"\n正在解压: {zip_file.name}")

            try:
                with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                    if skip_existing:
                        # 逐个文件检查，跳过已存在的
                        extracted_count = 0
                        skipped_count = 0
                        for file_info in zip_ref.infolist():
                            dest_path = output_path / file_info.filename
                            if dest_path.exists():
                                skipped_count += 1
                            else:
                                zip_ref.extract(file_info, output_path)
                                extracted_count += 1
                        if skipped_count > 0:
                            print(f"  跳过 {skipped_count} 个已存在文件，解压 {extracted_count} 个新文件")
                    else:
                        # 全部解压（覆盖已存在的）
                        zip_ref.extractall(output_path)

                # 可选：删除已解压的 zip 文件
                if delete_zips_after_extract:
                    os.remove(zip_file)
                    print(f"  已删除: {zip_file.name}")

            except Exception as e:
                print(f"  解压失败: {e}")

            bar()

    print(f"\n完成！解压了 {len(zip_files)} 个文件")
    print(f"输出目录: {output_path.absolute()}")


if __name__ == "__main__":
    extract_all_zips()
