import pandas as pd

# ================== 配置区域 ==================
# 本地 parquet 文件路径（需要先从 HuggingFace 手动下载）
# 下载地址: https://huggingface.co/datasets/poloclub/diffusiondb
# metadata_file = "./metadata.parquet"   # 2M版本 (200万图像)
metadata_file = "./metadata-large.parquet"  # Large版本 (14M图像)
# =============================================

print(f"正在读取元数据文件: {metadata_file}")
df = pd.read_parquet(metadata_file)
print(f"已加载数据集，共 {len(df)} 条记录")

# 筛选 - 使用更精确的工业设计关键词
# 必须包含核心工业设计关键词 + 可选的产品类型关键词
core_keywords = ["industrial design", "product design", "product rendering"]
quality_indicators = ["professional", "studio", "photorealistic", "high quality", "detailed", "commercial", "rendering", "3d render"]
exclude_keywords = ["anime", "cartoon", "fanart", "nsfw", "portrait", "fashion", "character", "woman", "man", "girl", "boy", "person", "human"]

# 构建匹配模式：必须包含核心关键词之一
core_pattern = "|".join(core_keywords)
exclude_pattern = "|".join(exclude_keywords)

filtered = df[
    # 必须包含核心工业设计关键词
    df['prompt'].str.contains(core_pattern, case=False, na=False)

    # 排除不相关的内容（人物、动漫等）
    & ~df['prompt'].str.contains(exclude_pattern, case=False, na=False)

    # # NSFW 过滤【可选, 根据需要打开注释】
    # & (df['prompt_nsfw'] < 0.2)
    # & (df['image_nsfw'] < 0.2)
]

# 进一步筛选：prompt 长度合理（太短可能是低质量） | （可选，取消注释以启用）
# filtered = filtered[filtered['prompt'].str.len() > 50]

# 优先包含质量指示词的结果（可选，取消注释以启用）
# quality_pattern = "|".join(quality_indicators)
# filtered = filtered[filtered['prompt'].str.contains(quality_pattern, case=False, na=False)]

print(f"找到 {len(filtered)} 张图像")

# 统计需要下载的压缩包数量（每个 part_id 对应一个 zip 文件）
unique_part_count = filtered['part_id'].nunique()
print(f"需要下载 {unique_part_count} 个压缩包文件 (zip)")

# 估算下载大小（每个压缩包约 500M）
avg_zip_size_mb = 500
total_size_gb = (unique_part_count * avg_zip_size_mb) / 1024
print(f"估算下载大小: {total_size_gb:.1f} GB （按每个压缩包{avg_zip_size_mb}M估算）")

# 显示 part_id 的范围
part_ids = sorted(filtered['part_id'].unique())
print(f"part_id 范围: {min(part_ids)} ~ {max(part_ids)}")

filtered.to_parquet("product_industrial_design_filtered.parquet")
print("已保存到: product_industrial_design_filtered.parquet")
