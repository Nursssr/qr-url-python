from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from enum import Enum
from PIL import Image
import io, base64
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers import (SquareModuleDrawer, RoundedModuleDrawer,                                            GappedSquareModuleDrawer, CircleModuleDrawer)
from qrcode.image.styles.colormasks import SolidFillColorMask
from fastapi.middleware.cors import CORSMiddleware

# FastAPI
app = FastAPI(
    title="QR Code Generator API",
    description="Генератор QR-кодов с кастомными формами модулей, цветами и логотипом",
    version="1.0.0"
)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Разрешаем CORS для фронтенда
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # для разработки
    allow_methods=["*"],
    allow_headers=["*"],
)

# ENUM
class BodyShape(str, Enum):
    square = "square"
    rounded = "rounded"
    gapped = "gapped"
    circle = "circle"

# Функции
def hex_to_rgb(val: str):
    val = val.lstrip("#")
    if len(val) == 3:
        val = "".join(ch*2 for ch in val)
    return tuple(int(val[i:i+2],16) for i in (0,2,4))

def get_module_drawer(shape: BodyShape):
    if shape == BodyShape.square:
        return SquareModuleDrawer()
    elif shape == BodyShape.rounded:
        return RoundedModuleDrawer()
    elif shape == BodyShape.gapped:
        return GappedSquareModuleDrawer()
    elif shape == BodyShape.circle:
        return CircleModuleDrawer()
    else:
        return SquareModuleDrawer()

# Маршруты
@app.get("/", response_class=HTMLResponse)
async def index():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/generate/")
async def generate_qr(
    url: str = Form(..., description="URL для QR-кода"),
    fill_color: str = Form("#000000", description="Цвет точек QR"),
    back_color: str = Form("#ffffff", description="Цвет фона QR"),
    body_shape: BodyShape = Form(BodyShape.square, description="Форма модулей QR"),
    logo: UploadFile = File(None, description="Логотип в центре QR"),
    format: str = Form("PNG", description="Формат файла (PNG или PDF)")
):
    """Генерация QR-кода с кастомной формой модулей и логотипом."""
    try:
        drawer = get_module_drawer(body_shape)
        color_mask = SolidFillColorMask(
            back_color=hex_to_rgb(back_color),
            front_color=hex_to_rgb(fill_color)
        )

        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)

        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=drawer,
            color_mask=color_mask
        ).convert("RGBA")

        # Вставка логотипа
        if logo and logo.filename:
            data = await logo.read()
            logo_img = Image.open(io.BytesIO(data))
            if logo_img.mode != "RGBA":
                logo_img = logo_img.convert("RGBA")
            qr_w, qr_h = img.size
            logo_size = qr_w // 5
            logo_img = logo_img.resize((logo_size, logo_size), Image.LANCZOS)
            pos = ((qr_w-logo_size)//2, (qr_h-logo_size)//2)
            mask = logo_img.split()[3] if logo_img.mode=="RGBA" else None
            img.paste(logo_img, pos, mask=mask)

        buffer = io.BytesIO()
        save_format = "PDF" if format.upper()=="PDF" else "PNG"
        if save_format=="PDF":
            img = img.convert("RGB")
        img.save(buffer, format=save_format)
        buffer.seek(0)

        encoded = base64.b64encode(buffer.getvalue()).decode()
        mime_type = "application/pdf" if save_format=="PDF" else "image/png"
        data_url = f"data:{mime_type};base64,{encoded}"

        return {"data_url": data_url, "mime": mime_type, "format": save_format.lower()}

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})