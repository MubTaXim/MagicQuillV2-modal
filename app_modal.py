"""
MagicQuill V2 - Modal-optimized application entry point.
This file is specifically designed for Modal deployment with proper Gradio lifecycle handling.
"""

import sys
import os
# Add local component to path for patched version
sys.path.append("/root/temp_component")
import gradio as gr
from gradio_magicquillv2 import MagicQuillV2
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.routing import Mount
from contextlib import asynccontextmanager
import base64
from PIL import Image, ImageOps
import io
import random
import time
import torch
import json

# Try importing as a package (recommended)
from edit import KontextEditModel, SAM
from util import (
    load_and_preprocess_image,
    read_base64_image as read_base64_image_utils,
    create_alpha_mask,
    tensor_to_base64,
    get_mask_bbox
)

# Global model variables - initialized lazily
kontext_model = None
sam_model = None

def initialize_models():
    """Initialize models - called once when the app starts."""
    global kontext_model, sam_model
    if kontext_model is None:
        print("Initializing models...")
        kontext_model = KontextEditModel()
        sam_model = SAM()
        print("Models initialized.")

css = """
.ms {
    width: 60%;
    margin: auto
}
"""

def generate(merged_image, total_mask, original_image, add_color_image, add_edge_mask, remove_edge_mask, fill_mask, add_prop_image, positive_prompt, negative_prompt, fine_edge, fix_perspective, grow_size, edge_strength, color_strength, local_strength, seed, steps, cfg):
    print("prompt is:", positive_prompt)
    print("other parameters:", negative_prompt, fine_edge, fix_perspective, grow_size, edge_strength, color_strength, local_strength, seed, steps, cfg)
    
    if kontext_model is None:
        raise RuntimeError("KontextEditModel not initialized")

    # Preprocess inputs
    merged_image_tensor = load_and_preprocess_image(read_base64_image_utils(merged_image))
    total_mask_tensor = create_alpha_mask(read_base64_image_utils(total_mask))
    original_image_tensor = load_and_preprocess_image(read_base64_image_utils(original_image))
    
    if add_color_image:
        add_color_image_tensor = load_and_preprocess_image(read_base64_image_utils(add_color_image))
    else:
        add_color_image_tensor = original_image_tensor
        
    add_mask = create_alpha_mask(read_base64_image_utils(add_edge_mask)) if add_edge_mask else torch.zeros_like(total_mask_tensor) 
    remove_mask = create_alpha_mask(read_base64_image_utils(remove_edge_mask)) if remove_edge_mask else torch.zeros_like(total_mask_tensor)
    add_prop_mask = create_alpha_mask(read_base64_image_utils(add_prop_image)) if add_prop_image else torch.zeros_like(total_mask_tensor)
    fill_mask_tensor = create_alpha_mask(read_base64_image_utils(fill_mask)) if fill_mask else torch.zeros_like(total_mask_tensor)

    # DEBUG: Print mask info to verify data flow
    print(f"DEBUG: add_edge_mask received: {bool(add_edge_mask)}, add_mask sum: {torch.sum(add_mask).item():.2f}")
    print(f"DEBUG: remove_edge_mask received: {bool(remove_edge_mask)}, remove_mask sum: {torch.sum(remove_mask).item():.2f}")
    print(f"DEBUG: total_mask sum: {torch.sum(total_mask_tensor).item():.2f}")

    # Determine flag and modify prompt
    flag = "kontext"
    if torch.sum(add_prop_mask) > 0:
        flag = "foreground"
        positive_prompt = "Fill in the white region naturally and adapt the foreground into the background. Fix the perspective of the foreground object if necessary. " + positive_prompt
    elif torch.sum(fill_mask_tensor).item() > 0:
        flag = "local"
    elif (torch.sum(remove_mask).item() > 0 and torch.sum(add_mask).item() == 0):
        positive_prompt = "remove the instance"
        flag = "removal"
    elif (torch.sum(add_mask).item() > 0 or torch.sum(remove_mask).item() > 0 or (not torch.equal(original_image_tensor, add_color_image_tensor))):
        flag = "precise_edit"
    
    print("positive prompt: ", positive_prompt)
    print("current flag: ", flag)

    final_image, condition, mask = kontext_model.process(
        original_image_tensor,
        add_color_image_tensor,
        merged_image_tensor,
        positive_prompt,
        total_mask_tensor,
        add_mask,
        remove_mask,
        add_prop_mask,
        fill_mask_tensor,
        fine_edge,
        fix_perspective,
        edge_strength,
        color_strength,
        local_strength,
        grow_size,
        seed,
        steps,
        cfg,
        flag,
    )

    # tensor_to_base64 returns pure base64 string
    # tensor_to_base64 returns pure base64 string
    res_base64 = tensor_to_base64(final_image, quality=80, method=6)
    return res_base64


def generate_image_handler(x, negative_prompt, fine_edge, fix_perspective, grow_size, edge_strength, color_strength, local_strength, seed, steps, cfg):
    try:
        res_base64 = generate(
            x["from_frontend"]["img"], 
            x["from_frontend"]["total_mask"], 
            x["from_frontend"]["original_image"], 
            x["from_frontend"]["add_color_image"], 
            x["from_frontend"]["add_edge_mask"], 
            x["from_frontend"]["remove_edge_mask"],
            x["from_frontend"]["fill_mask"],
            x["from_frontend"]["add_prop_image"], 
            x["from_backend"]["prompt"],
            negative_prompt,
            fine_edge,
            fix_perspective,
            grow_size,
            edge_strength,
            color_strength,
            local_strength,
            seed,
            steps,
            cfg
        )
        x["from_backend"]["generated_image"] = res_base64
    except Exception as e:
        print(f"Error in generation: {e}")
        x["from_backend"]["generated_image"] = None
    
    return x


# Build Gradio interface
with gr.Blocks(title="MagicQuill V2") as demo:
    with gr.Row():
        # Pass empty string for url to avoid URL construction issues
        ms = MagicQuillV2(url="")

    with gr.Row():
        with gr.Column():
            btn = gr.Button("Run", variant="primary")
        with gr.Column():
            with gr.Accordion("parameters", open=False):
                negative_prompt = gr.Textbox(
                    label="Negative Prompt",
                    value="",
                    interactive=True
                )
                fine_edge = gr.Radio(
                    label="Fine Edge",
                    choices=['enable', 'disable'],
                    value='disable',
                    interactive=True
                )
                fix_perspective = gr.Radio(
                    label="Fix Perspective",
                    choices=['enable', 'disable'],
                    value='disable',
                    interactive=True
                )
                grow_size = gr.Slider(
                    label="Grow Size",
                    minimum=10,
                    maximum=100,
                    value=50,
                    step=1,
                    interactive=True
                )
                edge_strength = gr.Slider(
                    label="Edge Strength",
                    minimum=0.0,
                    maximum=5.0,
                    value=0.6,
                    step=0.01,
                    interactive=True
                )
                color_strength = gr.Slider(
                    label="Color Strength",
                    minimum=0.0,
                    maximum=5.0,
                    value=1.5,
                    step=0.01,
                    interactive=True
                )
                local_strength = gr.Slider(
                    label="Local Strength",
                    minimum=0.0,
                    maximum=5.0,
                    value=0.7,
                    step=0.01,
                    interactive=True
                )
                seed = gr.Number(
                    label="Seed",
                    value=42,
                    precision=0,
                    interactive=True
                )
                steps = gr.Slider(
                    label="Steps",
                    minimum=1,
                    maximum=100,
                    value=28,
                    step=1,
                    interactive=True
                )
                cfg = gr.Slider(
                    label="CFG Scale",
                    minimum=1.0,
                    maximum=20.0,
                    value=3.5,
                    step=0.1,
                    interactive=True
                )

        btn.click(generate_image_handler, inputs=[ms, negative_prompt, fine_edge, fix_perspective, grow_size, edge_strength, color_strength, local_strength, seed, steps, cfg], outputs=ms)

# Configure queue for better session resilience
demo.queue(
    max_size=10,                    # Max concurrent requests in queue
    default_concurrency_limit=1,    # Process one at a time (GPU bound)
    status_update_rate=5,           # Send status updates every 5 seconds
    api_open=True                   # Allow API access
)


# Create the combined ASGI app with lifespan
@asynccontextmanager
async def lifespan(app):
    """Lifespan context manager - initialize models on startup."""
    initialize_models()
    yield
    # Cleanup if needed

# Create FastAPI app with lifespan
fastapi_app = FastAPI(lifespan=lifespan)
fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom API endpoints
@fastapi_app.post("/magic_quill/process_background_img")
async def process_background_img(request: Request):
    global kontext_model, sam_model
    if kontext_model is None:
        initialize_models()
    
    img = await request.json()
    from util import process_background
    resized_img_tensor = process_background(img)
    resized_img_base64 = "data:image/webp;base64," + tensor_to_base64(
        resized_img_tensor, 
        quality=80,
        method=6
    )
    return resized_img_base64

@fastapi_app.post("/magic_quill/segmentation")
async def segmentation(request: Request):
    global sam_model
    if sam_model is None:
        initialize_models()
    
    json_data = await request.json()
    image_base64 = json_data.get("image", None)
    coordinates_positive = json_data.get("coordinates_positive", None)
    coordinates_negative = json_data.get("coordinates_negative", None)
    bboxes = json_data.get("bboxes", None)

    if sam_model is None:
        return {"error": "sam model not initialized"}

    # Process image
    image_tensor = load_and_preprocess_image(read_base64_image_utils(image_base64))

    # Process coordinates and bboxes
    pos_coordinates = None
    if coordinates_positive and len(coordinates_positive) > 0:
        pos_coordinates = []
        for coord in coordinates_positive:
            coord['x'] = int(round(coord['x']))
            coord['y'] = int(round(coord['y']))
            pos_coordinates.append({'x': coord['x'], 'y': coord['y']})
        pos_coordinates = json.dumps(pos_coordinates)
        
    neg_coordinates = None
    if coordinates_negative and len(coordinates_negative) > 0:
        neg_coordinates = []
        for coord in coordinates_negative:
            coord['x'] = int(round(coord['x']))
            coord['y'] = int(round(coord['y']))
            neg_coordinates.append({'x': coord['x'], 'y': coord['y']})
        neg_coordinates = json.dumps(neg_coordinates)
        
    bboxes_xyxy = None
    if bboxes and len(bboxes) > 0:
        valid_bboxes = []
        for bbox in bboxes:
            if (bbox.get("startX") is None or
                bbox.get("startY") is None or
                bbox.get("endX") is None or
                bbox.get("endY") is None):
                continue
            else:
                x_min = max(min(int(bbox["startX"]), int(bbox["endX"])), 0)
                y_min = max(min(int(bbox["startY"]), int(bbox["endY"])), 0)
                x_max = min(max(int(bbox["startX"]), int(bbox["endX"])), image_tensor.shape[2])
                y_max = min(max(int(bbox["startY"]), int(bbox["endY"])), image_tensor.shape[1])
                valid_bboxes.append((x_min, y_min, x_max, y_max))
        
        bboxes_xyxy = []
        for bbox in valid_bboxes:
            x_min, y_min, x_max, y_max = bbox
            bboxes_xyxy.append((x_min, y_min, x_max, y_max))

    print(f"Segmentation request: pos={pos_coordinates}, neg={neg_coordinates}, bboxes={bboxes_xyxy}")

    # Execute segmentation
    segmentation_image, segmentation_mask = sam_model.process(
        image_tensor, 
        coordinates_positive=pos_coordinates, 
        coordinates_negative=neg_coordinates, 
        bboxes=bboxes_xyxy
    )
    
    # Get bbox of the mask
    mask_bbox = get_mask_bbox(segmentation_mask)
    if mask_bbox:
        x_min, y_min, x_max, y_max = mask_bbox
        seg_bbox = {'startX': x_min, 'startY': y_min, 'endX': x_max, 'endY': y_max}
    else:
        seg_bbox = {'startX': 0, 'startY': 0, 'endX': 0, 'endY': 0}

    print(seg_bbox)
    
    # Convert result to base64
    image_base64_res = tensor_to_base64(segmentation_image)
    
    return {
        "error": False,
        "segmentation_image": "data:image/webp;base64," + image_base64_res, 
        "segmentation_bbox": seg_bbox
    }

# Mount Gradio app - use BlocksApp for proper lifecycle handling
app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7860)
