# 🪶 MagicQuill V2 - Modal Deployment

> **Interactive Image Editing with Layered Visual Cues** - Optimized for [Modal](https://modal.com) cloud deployment.

[![Project Page](https://img.shields.io/static/v1?label=Project&message=magicquill.art/v2&color=blue)](https://magicquill.art/v2/)
[![Paper](https://img.shields.io/badge/arxiv-2512.03046-b31b1b.svg)](https://arxiv.org/abs/2512.03046)
[![Original Repo](https://img.shields.io/badge/GitHub-MagicQuillV2-green)](https://github.com/magic-quill/MagicQuillV2)
[![License](https://img.shields.io/badge/License-CC%20BY--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-sa/4.0/)

This repository contains a **Modal-optimized** fork of MagicQuill V2, enabling easy cloud deployment with GPU access.

---

## 🚀 Quick Deploy to Modal

### Prerequisites

1. **Modal Account**: Sign up at [modal.com](https://modal.com)
2. **HuggingFace Token**: Get one at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)
3. **FLUX Access**: Accept the license at [FLUX.1-Kontext-dev](https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev) (required for model download)

### Step 1: Setup Modal CLI

```bash
pip install modal
modal setup
```

### Step 2: Add HuggingFace Secret

```bash
modal secret create huggingface-secret HF_TOKEN=your_token_here
```

### Step 3: Download Models (Run Once)

This downloads ~70GB of models to Modal's persistent storage. Costs ~$0.01.

```bash
modal run modal_deploy.py::download_models
```

### Step 4: Deploy!

```bash
modal deploy modal_deploy.py
```

Your app will be live at `https://your-username--magic-quill-v2-magicquillapp-serve.modal.run`

---

## 💰 Cost Estimates

| GPU | VRAM | Cost/Hour | Notes |
|-----|------|-----------|-------|
| A100-80GB | 80GB | ~$4.00 | **Recommended** - No memory issues |
| A100-40GB | 40GB | ~$3.22 | Minimum required, may be tight |
| H100 | 80GB | ~$4.50 | Fastest option |

**Pay only for what you use** - containers spin down after 2 minutes of inactivity.

---

## 🛠️ Development

### Local Testing with Modal

```bash
modal serve modal_deploy.py
```

This starts a dev server with hot-reload at `http://localhost:8000`.

### Local Deployment (Without Modal)

For local deployment with your own GPU:

```bash
pip install -r requirements.txt
python app.py
```

Requires ~40GB VRAM locally.

---

## 📁 Project Structure

```
├── modal_deploy.py      # Modal deployment configuration
├── app_modal.py         # Modal-optimized Gradio app
├── app.py               # Local deployment version
├── edit.py              # Core ML models (KontextEditModel, SAM)
├── util.py              # Utilities
├── src/                 # Pipeline source code
├── temp_component/      # Custom Gradio component
├── train/               # Training configurations
└── assets/              # Documentation images
```

---

## ✨ Features

- **Local Edit Brush**: Define target editing areas
- **Edge & Color Control**: Precise structural edits
- **Object Removal**: Clean removals with context awareness
- **Foreground Insertion**: Add objects with perspective correction
- **SAM Segmentation**: Precise object extraction

---

## 📖 Original Project

This is an optimized fork for Modal deployment. For the original project, paper, and full documentation:

- **Paper**: [arXiv:2512.03046](https://arxiv.org/abs/2512.03046)
- **Project Page**: [magicquill.art/v2](https://magicquill.art/v2/)
- **Original Repo**: [magic-quill/MagicQuillV2](https://github.com/magic-quill/MagicQuillV2)
- **V1 Version**: [ant-research/MagicQuill](https://github.com/ant-research/MagicQuill) (requires less VRAM)

---

## 📝 Citation

```bibtex
@article{liu2025magicquillv2,
  title={MagicQuill V2: Precise and Interactive Image Editing with Layered Visual Cues},
  author={Zichen Liu, Yue Yu, Hao Ouyang, Qiuyu Wang, Shuailei Ma, Ka Leong Cheng, Wen Wang, Qingyan Bai, Yuxuan Zhang, Yanhong Zeng, Yixuan Li, Xing Zhu, Yujun Shen, Qifeng Chen},
  journal={arXiv:2512.03046},
  year={2025}
}
```

---

## ⚠️ License

CC BY-SA 4.0. Do not use for generating harmful content.