"""
MagicQuill V2 - Optimized Modal Deployment

Architecture:
- CPU function: Downloads models to persistent volume (cheap, runs separately)
- GPU class: Serves the app with models pre-loaded (only runs during inference)

Usage:
  # First time: Download models (run once, costs ~$0.01)
  modal run modal_deploy.py::download_models

  # Deploy the web app
  modal deploy modal_deploy.py
  
  # Or serve locally for testing
  modal serve modal_deploy.py
"""

import modal
import os

app = modal.App("magic-quill-v2")

# Persistent volume for models (survives container restarts)
model_volume = modal.Volume.from_name("magic-quill-models", create_if_missing=True)

# ============================================================================
# Base image (shared between CPU and GPU functions)
# ============================================================================
# NOTE: We hardcode requirements instead of reading from file because
# filter_requirements() would run during image build when the file isn't available
base_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "libgl1-mesa-glx", "libglib2.0-0", "wget")
    # Pin huggingface_hub FIRST to ensure correct version
    .pip_install("huggingface_hub==0.24.7")  # Has both HfFolder and is_offline_mode
    # Install core ML packages with pinned versions from Aug/Sep 2024
    .pip_install(
        "transformers==4.47.0",  # Dec 2024 - compatible with diffusers 0.32.0
        "diffusers==0.32.0",     # Dec 2024 - has FluxIPAdapterMixin (Added in 0.32)
        "accelerate==1.0.1",     # Oct 2024 - stable
        "peft==0.14.0",          # Dec 2024 - compatible with transformer 4.47
        "datasets",
        "safetensors==0.4.5",    # Sep 2024 - stable
    )
    # Install other deps
    .pip_install(
        "easydict",
        "einops",
        "fastapi",
        "numpy",
        "opencv-python",
        "pillow",
        "protobuf",
        "requests",
        "scikit-image",
        "scipy",
        "git+https://github.com/facebookresearch/segment-anything.git",
        "sentencepiece",
        "spaces",
        "torch",
        "torchaudio",
        "torchvision",
        "tqdm",
        "uvicorn",
    )
    # Install gradio (needs HfFolder from huggingface_hub 0.24.x)
    .pip_install("gradio==5.4.0")
    .env({
        "HF_HOME": "/root/models/hf_cache",
        # Set preprocessor models path for edge_extraction.py
        "PREPROCESSORS_ROOT": "/root/models/preprocessors",
        # Optimize memory allocation to avoid fragmentation OOMs
        "PYTORCH_ALLOC_CONF": "expandable_segments:True",
    })
)

# ============================================================================
# GPU image (adds local source code for the app)
# ============================================================================
gpu_image = (
    base_image
    # Custom component source is mounted via add_local_dir(".") below
    # and imported via sys.path in app_modal.py
    .add_local_dir(
        ".", 
        remote_path="/root",
        ignore=["models", ".git", ".env", "venv", "__pycache__", "*.pyc"]
    )
    # Force cache invalidation: v2
)

# ============================================================================
# CPU FUNCTION: Download models (run separately, very cheap)
# ============================================================================
@app.function(
    image=base_image,
    volumes={"/root/models": model_volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=7200,  # 2 hours for large downloads (FLUX is ~67GB)
    # NO GPU - runs on cheap CPU!
)
def download_models():
    """
    Download all required models to the persistent volume.
    Run this ONCE before deploying: modal run modal_deploy.py::download_models
    
    Downloads:
      1. MagicQuillV2 models (v2_ckpt/, sam/, preprocessors/)
      2. FLUX.1-Kontext-dev base model (~67GB) - GATED, requires license acceptance!
    """
    import os
    from huggingface_hub import snapshot_download
    
    os.environ["HF_HOME"] = "/root/models/hf_cache"
    
    print("=" * 60)
    print("DOWNLOADING MODELS TO PERSISTENT VOLUME")
    print("=" * 60)
    
    # ========================================
    # 1. Download MagicQuillV2 custom models
    # ========================================
    v2_marker = "/root/models/v2_ckpt"
    sam_marker = "/root/models/sam"
    preprocessors_marker = "/root/models/preprocessors"
    
    if os.path.exists(v2_marker) and os.path.exists(sam_marker) and os.path.exists(preprocessors_marker):
        print("\n✓ MagicQuillV2 models already exist:")
        print("  - v2_ckpt/")
        print("  - sam/")
        print("  - preprocessors/")
    else:
        print("\n[1/2] Downloading MagicQuillV2 models...")
        print("Repo: LiuZichen/MagicQuillV2-models\n")
        
        try:
            snapshot_download(
                repo_id="LiuZichen/MagicQuillV2-models", 
                local_dir="/root/models",
                resume_download=True
            )
            print("✓ MagicQuillV2 models downloaded!")
        except Exception as e:
            print(f"✗ Error: {e}")
            raise
    
    # ========================================
    # 2. Pre-cache FLUX.1-Kontext-dev (~67GB)
    # ========================================
    # This is the base model used by the pipeline
    # It's gated - you MUST accept the license first at:
    # https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev
    
    flux_cache_dir = "/root/models/hf_cache/hub/models--black-forest-labs--FLUX.1-Kontext-dev"
    
    if os.path.exists(flux_cache_dir):
        print("\n✓ FLUX.1-Kontext-dev already cached!")
    else:
        print("\n[2/2] Pre-caching FLUX.1-Kontext-dev (~67GB)...")
        print("This is GATED - you must have accepted the license at:")
        print("https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev\n")
        
        try:
            snapshot_download(
                repo_id="black-forest-labs/FLUX.1-Kontext-dev",
                # Don't specify local_dir - let it use HF_HOME cache
                resume_download=True
            )
            print("✓ FLUX.1-Kontext-dev cached!")
        except Exception as e:
            print(f"\n✗ Error downloading FLUX model: {e}")
            print("\nMake sure you have:")
            print("  1. Accepted the license at https://huggingface.co/black-forest-labs/FLUX.1-Kontext-dev")
            print("  2. Your huggingface-secret has a valid HF_TOKEN with access")
            raise
    
    # ========================================
    # Verify all downloads
    # ========================================
    print("\n" + "=" * 60)
    print("VERIFYING DOWNLOADS")
    print("=" * 60)
    
    # Check MagicQuillV2 models
    for folder in ["v2_ckpt", "sam", "preprocessors"]:
        path = f"/root/models/{folder}"
        if os.path.exists(path):
            files = os.listdir(path)
            print(f"  ✓ {folder}/ ({len(files)} files)")
        else:
            print(f"  ✗ {folder}/ MISSING!")
    
    # Check FLUX cache
    if os.path.exists(flux_cache_dir):
        print(f"  ✓ FLUX.1-Kontext-dev (cached)")
    else:
        print(f"  ✗ FLUX.1-Kontext-dev NOT CACHED!")
    
    # Commit volume changes
    model_volume.commit()
    
    print("\n" + "=" * 60)
    print("ALL MODELS READY!")
    print("You can now deploy: modal deploy modal_deploy.py")
    print("=" * 60)


# ============================================================================
# GPU CLASS: Serve the MagicQuill app (only runs when needed)
# ============================================================================
@app.cls(
    image=gpu_image,
    gpu="A100-80GB",  # Upgrade to 80GB to fit Flux without CPU offload (faster!)
    timeout=600,  # 10 minutes per request max
    container_idle_timeout=120,  # Keep container alive 2 min after last request
    volumes={"/root/models": model_volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    allow_concurrent_inputs=4,  # Handle multiple requests per container
)
class MagicQuillApp:
    """
    GPU-accelerated MagicQuill server.
    Uses @modal.enter() to load models once at container startup.
    """
    
    @modal.enter()
    def startup(self):
        """Verify models exist when container starts."""
        import os
        
        # Set environment variables
        os.environ["HF_HOME"] = "/root/models/hf_cache"
        os.environ["PREPROCESSORS_ROOT"] = "/root/models/preprocessors"
        
        print("=" * 60)
        print("INITIALIZING GPU CONTAINER")
        print("=" * 60)
        
        # Verify all model directories exist
        required_dirs = [
            ("/root/models/v2_ckpt", "LoRA checkpoints"),
            ("/root/models/sam", "SAM model"),
            ("/root/models/preprocessors", "Preprocessor models"),
        ]
        
        all_present = True
        for path, name in required_dirs:
            if os.path.exists(path):
                files = os.listdir(path)
                print(f"✓ {name}: {len(files)} files")
            else:
                print(f"✗ {name}: MISSING at {path}")
                all_present = False
        
        if not all_present:
            raise RuntimeError(
                "Models not found! Run 'modal run modal_deploy.py::download_models' first."
            )
        
        print("\n✓ All models verified")
        print("✓ Container ready to serve requests")
        print("=" * 60)
    
    @modal.asgi_app()
    def serve(self):
        """Return the FastAPI/Gradio app."""
        import os
        
        # Ensure env vars are set before importing app
        os.environ["HF_HOME"] = "/root/models/hf_cache"
        os.environ["PREPROCESSORS_ROOT"] = "/root/models/preprocessors"
        
        # Import and return the app from the Modal-optimized file
        from app_modal import app as fastapi_app
        return fastapi_app


# ============================================================================
# ALTERNATIVE: Cheaper GPU options (uncomment to use)
# ============================================================================
# NOTE: MagicQuill V2 requires ~40GB VRAM, so A100 is recommended.
# Cheaper options may run out of memory:
#
# @app.cls(
#     gpu="A100-40GB",  # ~$3.22/hour - 40GB VRAM (minimum required)
#     gpu="A100-80GB",  # ~$4.00/hour - 80GB VRAM (more headroom)
#     gpu="H100",       # ~$4.50/hour - Fastest, 80GB VRAM
# )


# ============================================================================
# LOCAL ENTRYPOINT: For development/testing
# ============================================================================
@app.local_entrypoint()
def main():
    """
    Local entrypoint for testing the deployment setup.
    """
    print("\n" + "=" * 60)
    print("MagicQuill V2 - Modal Deployment Helper")
    print("=" * 60)
    print("\n📦 Step 1: Download models (run once, ~$0.01)")
    print("   modal run modal_deploy.py::download_models")
    print("\n🚀 Step 2: Deploy the app")
    print("   modal deploy modal_deploy.py")
    print("\n🧪 For local testing with hot-reload:")
    print("   modal serve modal_deploy.py")
    print("\n⚠️  Note: Requires ~40GB VRAM (A100 recommended)")
    print("=" * 60 + "\n")
