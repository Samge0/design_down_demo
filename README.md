# DiffusionDB 产品设计图像下载器

从 [DiffusionDB](https://huggingface.co/datasets/poloclub/diffusiondb) 数据集中筛选和下载产品设计相关图像的工具。

---

## 快速开始

先下载 [https://huggingface.co/datasets/poloclub/diffusiondb/blob/main/metadata-large.parquet](https://huggingface.co/datasets/poloclub/diffusiondb/blob/main/metadata-large.parquet) 文件放在项目根目录

### 1. 安装依赖

```bash
# 安装uv - 可选
到 https://github.com/astral-sh/uv.git 这里根据提示安装

# 用uv创建项目指定的python环境
uv venv --python 3.12

# 激活python环境
.venv\Scripts\activate

# 安装项目依赖
uv pip install -r requirements.txt
```

### 2. 使用流程

按顺序运行以下脚本：

| 脚本 | 说明 |
|------|------|
| `01_fetch_metadata.py` | 从 HuggingFace 获取元数据，筛选工业设计相关的图像 |
| `02_down.py` | 下载筛选后的图像 zip 文件 |
| `03_unzip_files.py` | 解压下载的文件 |
| `04_filter_images.py` | 复制符合条件的目标图像到最终目录 |

---

## 配置说明

每个脚本顶部都有配置区域，可根据需要修改：

**01_fetch_metadata.py** - 修改筛选关键词
**02_down.py** - 设置下载目录
**03_unzip_files.py** - 设置解压目录
**04_filter_images.py** - 设置最终输出目录

---

## 项目结构

```
.
├── 01_fetch_metadata.py       # 获取并筛选元数据
├── 02_down.py                 # 下载图像
├── 03_unzip_files.py          # 解压文件
├── 04_filter_images.py        # 筛选最终图像
├── download.py                # 下载工具（被 02_down.py 调用）
├── requirements.txt           # Python 依赖
├── .gitignore                 # Git 忽略文件
└── README.md                  # 本文件
```

---

## 注意事项

- 下载的图像文件较大，请确保有足够的磁盘空间
- 默认使用 DiffusionDB 2M 版本，如需 14M Large 版本请修改配置
- 筛选关键词可在 `01_fetch_metadata.py` 中自定义
