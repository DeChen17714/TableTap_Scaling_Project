"""Menu management endpoints for TableTap."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import require_authenticated_restaurant
from ..models import MenuItem, Restaurant
from ..schemas import MenuItemResponse, MenuListResponse

router = APIRouter(prefix="/api/menu", tags=["menu"])

STATIC_ROOT = (Path(__file__).resolve().parents[1] / "static").resolve()
MENU_IMAGE_DIRECTORY = STATIC_ROOT / "menu"
MENU_IMAGE_DIRECTORY.mkdir(parents=True, exist_ok=True)
MENU_IMAGE_URL_PREFIX = "/static/menu"
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def _serialize_menu_item(menu_item: MenuItem) -> MenuItemResponse:
    """Convert a MenuItem ORM instance into a response DTO."""

    return MenuItemResponse(
        id=str(menu_item.id),
        name=menu_item.name,
        description=menu_item.description,
        price=float(menu_item.price or Decimal(0)),
        category=menu_item.category,
        image_url=menu_item.image_url,
        available=bool(menu_item.available),
        created_at=menu_item.created_at,
        updated_at=menu_item.updated_at,
    )


def _store_menu_image(upload: UploadFile, *, restaurant: Restaurant) -> str:
    """Persist an uploaded image locally and return the served URL."""

    if upload.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image must be a PNG or JPEG file.",
        )

    file_bytes = upload.file.read()
    if len(file_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image must be 5 MB or smaller.",
        )

    restaurant_slug = str(restaurant.id)
    image_identifier = uuid.uuid4().hex
    file_extension = Path(upload.filename or "image").suffix.lower() or ".png"
    if file_extension not in {".png", ".jpg", ".jpeg"}:
        file_extension = ".png"
    target_directory = MENU_IMAGE_DIRECTORY / restaurant_slug
    target_directory.mkdir(parents=True, exist_ok=True)
    target_path = target_directory / f"{image_identifier}{file_extension}"

    with target_path.open("wb") as image_file:
        image_file.write(file_bytes)

    # Reset the stream so FastAPI can re-read the upload if the caller inspects it later
    upload.file.seek(0)

    return f"{MENU_IMAGE_URL_PREFIX}/{restaurant_slug}/{target_path.name}"


def _remove_local_image(image_url: str | None) -> None:
    """Delete a previously stored image if it lives under the static directory."""

    if not image_url or not image_url.startswith(MENU_IMAGE_URL_PREFIX):
        return

    relative_path = image_url.replace(MENU_IMAGE_URL_PREFIX, "", 1).lstrip("/")
    candidate_path = MENU_IMAGE_DIRECTORY / relative_path
    try:
        candidate_path.unlink(missing_ok=True)
        parent_directory = candidate_path.parent
        while parent_directory.is_dir() and parent_directory != MENU_IMAGE_DIRECTORY:
            if any(parent_directory.iterdir()):
                break
            parent_directory.rmdir()
            parent_directory = parent_directory.parent
    except OSError:
        return


@router.get("", response_model=MenuListResponse)
async def list_menu_items(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> MenuListResponse:
    """Return all menu items for the authenticated restaurant."""

    menu_records = (
        db.query(MenuItem)
        .filter(MenuItem.restaurant_id == restaurant.id)
        .order_by(MenuItem.category.asc(), MenuItem.name.asc())
        .all()
    )
    return MenuListResponse(menu_items=[_serialize_menu_item(record) for record in menu_records])


@router.post("", response_model=MenuItemResponse, status_code=status.HTTP_201_CREATED)
async def create_menu_item(
    name: str = Form(...),
    description: str | None = Form(default=None),
    price: str = Form(...),
    category: str = Form(...),
    available: str | None = Form(default="true"),
    image: UploadFile | None = File(default=None),
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> MenuItemResponse:
    """Create a new menu item for the authenticated restaurant."""

    try:
        price_value = Decimal(price)
    except (InvalidOperation, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Price must be a valid number.")

    available_flag = True
    if available is not None:
        available_flag = available.strip().lower() in {"true", "1", "yes", "on"}

    image_url: str | None = None
    if image and image.filename:
        image_url = _store_menu_image(image, restaurant=restaurant)

    menu_item = MenuItem(
        restaurant_id=restaurant.id,
        name=name.strip(),
        description=description.strip() if description else None,
        price=price_value,
        category=category.strip(),
        image_url=image_url,
        available=available_flag,
    )

    db.add(menu_item)
    db.commit()
    db.refresh(menu_item)

    return _serialize_menu_item(menu_item)


@router.put("/{item_id}", response_model=MenuItemResponse)
async def update_menu_item(
    item_id: uuid.UUID,
    name: str | None = Form(default=None),
    description: str | None = Form(default=None),
    price: str | None = Form(default=None),
    category: str | None = Form(default=None),
    available: str | None = Form(default=None),
    image: UploadFile | None = File(default=None),
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> MenuItemResponse:
    """Update an existing menu item."""

    menu_item = (
        db.query(MenuItem)
        .filter(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant.id)
        .first()
    )
    if menu_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")

    if name is not None:
        menu_item.name = name.strip()
    if description is not None:
        menu_item.description = description.strip() if description else None
    if category is not None:
        menu_item.category = category.strip()
    if price is not None:
        try:
            menu_item.price = Decimal(price)
        except (InvalidOperation, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Price must be a valid number.")
    if available is not None:
        menu_item.available = available.strip().lower() in {"true", "1", "yes", "on"}
    if image and image.filename:
        new_image_url = _store_menu_image(image, restaurant=restaurant)
        _remove_local_image(menu_item.image_url)
        menu_item.image_url = new_image_url

    menu_item.updated_at = datetime.utcnow()
    db.add(menu_item)
    db.commit()
    db.refresh(menu_item)

    return _serialize_menu_item(menu_item)


@router.delete("/{item_id}", status_code=status.HTTP_200_OK)
async def delete_menu_item(
    item_id: uuid.UUID,
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Remove a menu item."""

    menu_item = (
        db.query(MenuItem)
        .filter(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant.id)
        .first()
    )
    if menu_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")

    _remove_local_image(menu_item.image_url)

    db.delete(menu_item)
    db.commit()

    return {"message": "Menu item deleted successfully"}


__all__ = [
    "router",
    "list_menu_items",
    "create_menu_item",
    "update_menu_item",
    "delete_menu_item",
]
