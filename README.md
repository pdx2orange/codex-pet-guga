# 管理员 · Codex 桌宠

“咕咕嘎嘎”形象的codex宠物。

小管理员会在打招呼时眨一只眼，等你确认时合起翅膀，检查完工作后眯着眼笑。

[**下载桌宠 ZIP（1.8 MB）**](https://raw.githubusercontent.com/pdx2orange/codex-pet-guga/refs/tags/v1.0.2/dist/codex-pet-guga.zip) · [全部动作](previews/all-actions.gif) · [注视预览](previews/gaze.gif) · [English](#english)

![管理员挥翅眨眼、跳跃大笑、委屈挤眼，以及等待、工作和检查时的表情](previews/expressions.gif)

适用于支持 **V3 自定义桌宠** 的 Codex 桌面客户端。包含 7 组日常动作、8 个移动方向和 16 个注视方向。透明背景，无需运行安装脚本。

**v1.0.2** 调整了挥翅、歪头和八向跑动的衔接。跳跃时白色肚皮保持饱满，落地后轻轻回到待机姿势。

## 安装

1. 点击上方的 **下载桌宠 ZIP**，解压后找到 `gugugaga-expressions` 文件夹。
2. 打开下表中的桌宠目录。如果没有 `pets` 文件夹，先创建它。
3. 将整个 `gugugaga-expressions` 文件夹复制进去。若已有同名文件夹，先备份旧版。
4. 在 Codex 的 **设置 → Pets（桌宠）** 中刷新列表，选择 **管理员**。如果列表没有更新，完全退出客户端后重新打开。

| 系统 | 打开方式 | 默认桌宠目录 |
| --- | --- | --- |
| macOS | 在 Finder 按 `⌘ Shift G` | `~/.codex/pets` |
| Windows | 在文件资源管理器地址栏粘贴路径 | `%USERPROFILE%\.codex\pets` |

如果自定义了 `CODEX_HOME`，请使用该目录下的 `pets` 文件夹。

### 找不到「管理员」？

检查解压后有没有多套一层文件夹。最终的目录结构应为

```text
pets/
└── gugugaga-expressions/
    ├── pet.json
    └── spritesheet.webp
```

如果下载的是 GitHub 的 **Code → Download ZIP**，只需取出其中的 `gugugaga-expressions` 文件夹。预览图和压缩包都不用复制到 `pets`。

### 更新与卸载

更新时，请将同一版本的两个文件一起替换。卸载时，先在 Codex 切换到其他桌宠或关闭桌宠，再将 `gugugaga-expressions` 文件夹移出 `pets`。

## English

**管理员 (Admin)** is a Codex pet based on the penguin-suited “Gugugaga” character for desktop clients with V3 custom pet support.

1. [Download the pet ZIP](https://raw.githubusercontent.com/pdx2orange/codex-pet-guga/refs/tags/v1.0.2/dist/codex-pet-guga.zip) and extract it.
2. Copy the entire `gugugaga-expressions` folder into `~/.codex/pets` on macOS or `%USERPROFILE%\.codex\pets` on Windows. If you set `CODEX_HOME`, use its `pets` subfolder. Create the folder if needed.
3. Refresh **Settings → Pets** in Codex and select **管理员**. If the entry is missing, check the folder structure above and restart Codex.

The ZIP contains only `pet.json` and `spritesheet.webp`. No installer or scripts are required.

## 重建动画

安装桌宠只需要上面的 ZIP。要修改动作，请克隆包含版本标签的仓库，准备 Python 3、NumPy、Pillow 和 Node.js，在仓库根目录运行以下命令。

```sh
python3 tools/rebuild.py
```

脚本从本地 Git 标签 `v1.0.1` 读取原版图集，重建动作并逐像素比对当前图集。若没有本地标签，可用 `--base` 指定原版的 `spritesheet.webp`。修改动作后，使用 `--output` 输出到新文件，保留现有版本。

```sh
python3 tools/rebuild.py --output updated.webp
```
