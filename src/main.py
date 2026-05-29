from fastapi import FastAPI, HTTPException, Query, Response, status
from typing import Optional, List
from datetime import datetime
import uuid
from decimal import Decimal, ROUND_HALF_UP

def round_monetary(val) -> float:
    if val is None:
        return 0.0
    dec_val = Decimal(str(val))
    return float(dec_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


from src.db import (
    CATEGORIES, INGREDIENTS, PRICE_HISTORY, LABOR_RATES, RECIPES, SETTINGS,
    PACKAGING_ITEMS, PACKAGING_PRICE_HISTORY, PACKAGING_KITS, ENERGY_RATES,
    OVERHEAD_CONFIG, LABOR_RATE_HISTORY
)
from src.schemas import (
    CategoryCreate, CategoryUpdate, CategoryResponse,
    IngredientCreate, IngredientUpdate, IngredientResponse,
    PriceHistoryResponse, RecipeCreate, RecipeUpdate, RecipeResponse,
    RecipeIngredientLineCreate, RecipeIngredientLineResponse,
    RecipeSubRecipeLineCreate, RecipeSubRecipeLineResponse,
    RecipePackagingLineCreate, RecipePackagingLineResponse,
    LaborRateCreate, LaborRateUpdate, LaborRateResponse, LaborRateHistoryResponse,
    SettingsUpdate, PackagingItemCreate, PackagingItemUpdate, PackagingItemResponse,
    PackagingPriceHistoryResponse, PackagingKitCreate, PackagingKitResponse,
    EnergyRatesUpdate, EnergyRatesResponse, OverheadConfigUpdate, OverheadConfigResponse
)

app = FastAPI(title="GastroManager API - Sprint 1 Complete")

# Exception handler to match generic validation formats
@app.exception_handler(ValueError)
async def value_error_exception_handler(request, exc):
    return Response(
        status_code=422,
        content=f'{{"detail": [{{"loc": ["body", "value"], "msg": "{str(exc)}", "type": "value_error"}}]}}',
        media_type="application/json"
    )


# ==============================================================================
# Ingredient Categories Endpoints
# ==============================================================================

@app.post("/api/v1/ingredient-categories", response_model=CategoryResponse, status_code=201)
def create_category(payload: CategoryCreate):
    name_stripped = payload.name.strip()
    
    # Check duplicate case-insensitive
    if any(c["name"].lower() == name_stripped.lower() for c in CATEGORIES):
        raise HTTPException(status_code=400, detail="Category already exists")
        
    category = {
        "id": str(uuid.uuid4()),
        "name": name_stripped
    }
    CATEGORIES.append(category)
    return category


@app.get("/api/v1/ingredient-categories", response_model=List[CategoryResponse])
def list_categories():
    return CATEGORIES


@app.get("/api/v1/ingredient-categories/{id}", response_model=CategoryResponse)
def get_category(id: str):
    for c in CATEGORIES:
        if c["id"] == id:
            return c
    raise HTTPException(status_code=404, detail="Category not found")


@app.put("/api/v1/ingredient-categories/{id}", response_model=CategoryResponse)
def rename_category(id: str, payload: CategoryUpdate):
    name_stripped = payload.name.strip()
    
    category = None
    for c in CATEGORIES:
        if c["id"] == id:
            category = c
            break
            
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
        
    # Check duplicate case-insensitive (excluding itself)
    if any(c["name"].lower() == name_stripped.lower() and c["id"] != id for c in CATEGORIES):
        raise HTTPException(status_code=400, detail="Another category has this name")
        
    category["name"] = name_stripped
    return category


@app.delete("/api/v1/ingredient-categories/{id}", status_code=200)
def delete_category(id: str):
    category_exists = any(c["id"] == id for c in CATEGORIES)
    if not category_exists:
        raise HTTPException(status_code=404, detail="Category not found")
        
    # Block deletion if assigned to any active ingredients
    has_active_ingredients = any(i["category_id"] == id and i["is_active"] for i in INGREDIENTS)
    if has_active_ingredients:
        raise HTTPException(
            status_code=400,
            detail="Category cannot be deleted because it is assigned to active ingredients."
        )
        
    # Delete
    idx = -1
    for i, c in enumerate(CATEGORIES):
        if c["id"] == id:
            idx = i
            break
    if idx != -1:
        CATEGORIES.pop(idx)
    return {"message": "Category deleted successfully"}


# ==============================================================================
# Ingredients Endpoints (MODULE 1)
# ==============================================================================

@app.post("/api/v1/ingredients", response_model=IngredientResponse, status_code=201)
def create_ingredient(payload: IngredientCreate):
    name_stripped = payload.name.strip()
    
    # Validate category_id exists if provided
    if payload.category_id:
        if not any(c["id"] == payload.category_id for c in CATEGORIES):
            raise HTTPException(status_code=400, detail="Category not found")
            
    # Check duplicate case-insensitive name
    if any(i["name"].lower() == name_stripped.lower() and i["is_active"] for i in INGREDIENTS):
        raise HTTPException(status_code=400, detail="An ingredient with this name already exists")
        
    # Calculate unit cost
    cost_per_base_unit = payload.purchase_price / payload.purchase_quantity_in_base_unit
    
    timestamp = datetime.utcnow().isoformat()
    ingredient = {
        "id": str(uuid.uuid4()),
        "name": name_stripped,
        "base_unit": payload.base_unit,
        "purchase_quantity_in_base_unit": payload.purchase_quantity_in_base_unit,
        "purchase_price": payload.purchase_price,
        "cost_per_base_unit": round(cost_per_base_unit, 6),
        "price_source": "MANUAL",
        "is_active": True,
        "category_id": payload.category_id,
        "notes": payload.notes,
        "created_at": timestamp,
        "updated_at": timestamp
    }
    INGREDIENTS.append(ingredient)
    return ingredient


@app.get("/api/v1/ingredients", response_model=List[IngredientResponse])
def list_ingredients(
    response: Response,
    search: Optional[str] = None,
    category_id: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: str = "asc",
    page: Optional[int] = None,
    page_size: Optional[int] = None
):
    # Only active ingredients appear in the main catalog
    active_list = [i for i in INGREDIENTS if i["is_active"]]
    
    # Search
    if search:
        active_list = [i for i in active_list if search.lower() in i["name"].lower()]
        
    # Filter
    if category_id:
        active_list = [i for i in active_list if i["category_id"] == category_id]
        
    # Sort
    if sort_by:
        reverse = (sort_order.lower() == "desc")
        if sort_by == "cost_per_base_unit":
            active_list.sort(key=lambda x: x["cost_per_base_unit"], reverse=reverse)
        elif sort_by == "updated_at":
            active_list.sort(key=lambda x: x["updated_at"], reverse=reverse)
        elif sort_by == "name":
            active_list.sort(key=lambda x: x["name"].lower(), reverse=reverse)
            
    total_items = len(active_list)
    
    if page_size is not None:
        p = page or 1
        total_pages = max(1, (total_items + page_size - 1) // page_size)
        start_idx = (p - 1) * page_size
        end_idx = start_idx + page_size
        paginated_items = active_list[start_idx:end_idx]
        
        # Set headers for pagination matching
        response.headers["X-Total-Count"] = str(total_items)
        response.headers["X-Total-Pages"] = str(total_pages)
        return paginated_items
        
    return active_list


@app.get("/api/v1/ingredients/archived", response_model=List[IngredientResponse])
def list_archived_ingredients():
    return [i for i in INGREDIENTS if not i["is_active"]]


@app.get("/api/v1/ingredients/{id}", response_model=IngredientResponse)
def get_ingredient(id: str):
    for i in INGREDIENTS:
        if i["id"] == id:
            return i
    raise HTTPException(status_code=404, detail="Ingredient not found")


@app.put("/api/v1/ingredients/{id}", response_model=IngredientResponse)
def update_ingredient(id: str, payload: IngredientUpdate):
    ingredient = None
    for i in INGREDIENTS:
        if i["id"] == id:
            ingredient = i
            break
            
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
        
    # Check duplicate case-insensitive
    if payload.name:
        name_stripped = payload.name.strip()
        if any(i["name"].lower() == name_stripped.lower() and i["id"] != id and i["is_active"] for i in INGREDIENTS):
            raise HTTPException(status_code=400, detail="Another ingredient has this name")
        ingredient["name"] = name_stripped
        
    # Check Category existence
    if payload.category_id:
        if not any(c["id"] == payload.category_id for c in CATEGORIES):
            raise HTTPException(status_code=400, detail="Category not found")
        ingredient["category_id"] = payload.category_id
        
    if payload.notes is not None:
        ingredient["notes"] = payload.notes
        
    if payload.base_unit:
        ingredient["base_unit"] = payload.base_unit
        
    # Cost recalculation triggers if price or quantity changes
    price_changed = (payload.purchase_price is not None and payload.purchase_price != ingredient["purchase_price"])
    qty_changed = (payload.purchase_quantity_in_base_unit is not None and payload.purchase_quantity_in_base_unit != ingredient["purchase_quantity_in_base_unit"])
    
    old_price = ingredient["purchase_price"]
    
    if payload.purchase_price is not None:
        ingredient["purchase_price"] = payload.purchase_price
    if payload.purchase_quantity_in_base_unit is not None:
        ingredient["purchase_quantity_in_base_unit"] = payload.purchase_quantity_in_base_unit
        
    if price_changed or qty_changed:
        new_cost = ingredient["purchase_price"] / ingredient["purchase_quantity_in_base_unit"]
        ingredient["cost_per_base_unit"] = round(new_cost, 6)
        
        # Log to Price History
        history_entry = {
            "id": str(uuid.uuid4()),
            "ingredient_id": id,
            "old_price": old_price,
            "new_price": ingredient["purchase_price"],
            "price_source": "MANUAL",
            "changed_at": datetime.utcnow().isoformat()
        }
        PRICE_HISTORY.append(history_entry)
        
    ingredient["updated_at"] = datetime.utcnow().isoformat()
    return ingredient


@app.delete("/api/v1/ingredients/{id}")
def delete_ingredient(id: str, confirm: bool = False):
    ingredient = None
    for i in INGREDIENTS:
        if i["id"] == id:
            ingredient = i
            break
            
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
        
    # Count active recipes using this ingredient
    active_recipes = []
    for r in RECIPES:
        if r["status"] == "ACTIVE" and any(line["ingredient_id"] == id for line in r.get("ingredient_lines", [])):
            active_recipes.append(r)
            
    if len(active_recipes) > 0 and not confirm:
        raise HTTPException(
            status_code=409,
            detail=f"This ingredient is used in {len(active_recipes)} recipes. Deactivating it will mark those recipe lines as using an inactive ingredient."
        )
        
    # Soft delete deactivation
    ingredient["is_active"] = False
    ingredient["updated_at"] = datetime.utcnow().isoformat()
    return {"message": "Ingredient deactivated successfully", "is_active": False}


@app.post("/api/v1/ingredients/{id}/restore", response_model=IngredientResponse)
def restore_ingredient(id: str):
    ingredient = None
    for i in INGREDIENTS:
        if i["id"] == id:
            ingredient = i
            break
            
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
        
    ingredient["is_active"] = True
    ingredient["updated_at"] = datetime.utcnow().isoformat()
    return ingredient


@app.get("/api/v1/ingredients/{id}/price-history", response_model=List[PriceHistoryResponse])
def get_ingredient_price_history(id: str):
    return [ph for ph in PRICE_HISTORY if ph["ingredient_id"] == id]


@app.get("/api/v1/ingredients/{id}/affected-recipes")
def get_affected_recipes(id: str):
    active_recipes = []
    for r in RECIPES:
        if r["status"] == "ACTIVE" and any(line["ingredient_id"] == id for line in r.get("ingredient_lines", [])):
            active_recipes.append(r)
    return {
        "count": len(active_recipes),
        "recipes": active_recipes
    }


# ==============================================================================
# Packaging Endpoints (MODULE 2)
# ==============================================================================

@app.post("/api/v1/packaging-items", response_model=PackagingItemResponse, status_code=201)
def create_packaging_item(payload: PackagingItemCreate):
    timestamp = datetime.utcnow().isoformat()
    item = {
        "id": str(uuid.uuid4()),
        "name": payload.name.strip(),
        "unit_cost": payload.unit_cost,
        "unit_description": payload.unit_description,
        "notes": payload.notes,
        "is_active": True,
        "created_at": timestamp,
        "updated_at": timestamp
    }
    PACKAGING_ITEMS.append(item)
    return item


@app.get("/api/v1/packaging-items", response_model=List[PackagingItemResponse])
def list_packaging_items(
    search: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: str = "asc"
):
    active_list = [p for p in PACKAGING_ITEMS if p["is_active"]]
    if search:
        active_list = [p for p in active_list if search.lower() in p["name"].lower()]
    if sort_by == "unit_cost":
        reverse = (sort_order.lower() == "desc")
        active_list.sort(key=lambda x: x["unit_cost"], reverse=reverse)
    return active_list


@app.get("/api/v1/packaging-items/{id}", response_model=PackagingItemResponse)
def get_packaging_item(id: str):
    for p in PACKAGING_ITEMS:
        if p["id"] == id:
            return p
    raise HTTPException(status_code=404, detail="Packaging item not found")


@app.put("/api/v1/packaging-items/{id}", response_model=PackagingItemResponse)
def update_packaging_item(id: str, payload: PackagingItemUpdate):
    item = None
    for p in PACKAGING_ITEMS:
        if p["id"] == id:
            item = p
            break
    if not item:
        raise HTTPException(status_code=404, detail="Packaging item not found")
        
    if payload.name:
        item["name"] = payload.name.strip()
    if payload.unit_description:
        item["unit_description"] = payload.unit_description
    if payload.notes is not None:
        item["notes"] = payload.notes
        
    if payload.unit_cost is not None and payload.unit_cost != item["unit_cost"]:
        old_price = item["unit_cost"]
        item["unit_cost"] = payload.unit_cost
        
        # Log to Price History
        PACKAGING_PRICE_HISTORY.append({
            "id": str(uuid.uuid4()),
            "packaging_item_id": id,
            "old_price": old_price,
            "new_price": payload.unit_cost,
            "changed_at": datetime.utcnow().isoformat()
        })
        
        # Recalculate all affected packaging kits
        for kit in PACKAGING_KITS:
            if any(line["packaging_item_id"] == id for line in kit["lines"]):
                # Recalculate kit total_cost live
                kit_cost = Decimal("0.0")
                for line in kit["lines"]:
                    itm = next(p for p in PACKAGING_ITEMS if p["id"] == line["packaging_item_id"])
                    kit_cost += Decimal(str(line["quantity"])) * Decimal(str(itm["unit_cost"]))
                kit["total_cost"] = float(kit_cost)
                
    item["updated_at"] = datetime.utcnow().isoformat()
    return item


@app.delete("/api/v1/packaging-items/{id}")
def delete_packaging_item(id: str):
    item = None
    for p in PACKAGING_ITEMS:
        if p["id"] == id:
            item = p
            break
    if not item:
        raise HTTPException(status_code=404, detail="Packaging item not found")
        
    # Check if used in active recipes
    active_recipes = []
    for r in RECIPES:
        if any(line.get("packaging_item_id") == id for line in r.get("packaging_lines", [])):
            active_recipes.append(r)
            
    if len(active_recipes) > 0:
        raise HTTPException(
            status_code=409,
            detail=f"This packaging item is used in {len(active_recipes)} recipes. Deactivating it may affect those recipes."
        )
        
    item["is_active"] = False
    item["updated_at"] = datetime.utcnow().isoformat()
    return {"message": "Packaging item deactivated", "is_active": False}


@app.get("/api/v1/packaging-items/{id}/price-history", response_model=List[PackagingPriceHistoryResponse])
def get_packaging_price_history(id: str):
    return [h for h in PACKAGING_PRICE_HISTORY if h["packaging_item_id"] == id]


@app.get("/api/v1/packaging-items/{id}/affected-recipes")
def get_packaging_affected_recipes(id: str):
    active_recipes = []
    for r in RECIPES:
        if any(line.get("packaging_item_id") == id for line in r.get("packaging_lines", [])):
            active_recipes.append(r)
    return {
        "count": len(active_recipes),
        "recipes": active_recipes
    }


@app.post("/api/v1/packaging-kits", response_model=PackagingKitResponse, status_code=201)
def create_packaging_kit(payload: PackagingKitCreate):
    # Calculate kit total cost
    total = Decimal("0.0")
    for line in payload.lines:
        item = None
        for p in PACKAGING_ITEMS:
            if p["id"] == line.packaging_item_id and p["is_active"]:
                item = p
                break
        if not item:
            raise HTTPException(status_code=400, detail="Active packaging item not found")
        total += Decimal(str(item["unit_cost"])) * Decimal(str(line.quantity))
        
    kit = {
        "id": str(uuid.uuid4()),
        "name": payload.name.strip(),
        "total_cost": float(total),
        "is_active": True,
        "lines": [{"packaging_item_id": line.packaging_item_id, "quantity": line.quantity} for line in payload.lines]
    }
    PACKAGING_KITS.append(kit)
    return kit


@app.get("/api/v1/packaging-kits/{id}", response_model=PackagingKitResponse)
def get_packaging_kit(id: str):
    for k in PACKAGING_KITS:
        if k["id"] == id:
            # Recalculate total_cost dynamically to reflect packaging item updates
            total = Decimal("0.0")
            for line in k["lines"]:
                item = next(p for p in PACKAGING_ITEMS if p["id"] == line["packaging_item_id"])
                total += Decimal(str(item["unit_cost"])) * Decimal(str(line["quantity"]))
            k["total_cost"] = float(total)
            return k
    raise HTTPException(status_code=404, detail="Packaging kit not found")


# ==============================================================================
# Utilities & Overhead Endpoints (MODULE 3)
# ==============================================================================

@app.put("/api/v1/energy-rates", response_model=EnergyRatesResponse)
def update_energy_rates(payload: EnergyRatesUpdate):
    rate = {
        "electricity_cost_per_hour": payload.electricity_cost_per_hour,
        "gas_cost_per_hour": payload.gas_cost_per_hour,
        "recorded_at": datetime.utcnow().isoformat()
    }
    ENERGY_RATES.append(rate)
    return rate


@app.get("/api/v1/energy-rates", response_model=EnergyRatesResponse)
def get_energy_rates():
    if len(ENERGY_RATES) == 0:
        return {
            "electricity_cost_per_hour": 0.0,
            "gas_cost_per_hour": 0.0,
            "recorded_at": datetime.utcnow().isoformat()
        }
    return ENERGY_RATES[-1]


@app.get("/api/v1/energy-rates/history", response_model=List[EnergyRatesResponse])
def get_energy_rates_history():
    return ENERGY_RATES


@app.post("/api/v1/labor-rates", response_model=LaborRateResponse, status_code=201)
def create_labor_rate(payload: LaborRateCreate):
    rate = {
        "id": str(uuid.uuid4()),
        "rate_name": payload.rate_name,
        "cost_per_hour": payload.cost_per_hour
    }
    LABOR_RATES.append(rate)
    return rate


@app.get("/api/v1/labor-rates", response_model=List[LaborRateResponse])
def list_labor_rates():
    return LABOR_RATES


@app.put("/api/v1/labor-rates/{id}", response_model=LaborRateResponse)
def update_labor_rate(id: str, payload: LaborRateUpdate):
    rate = None
    for r in LABOR_RATES:
        if r["id"] == id:
            rate = r
            break
    if not rate:
        raise HTTPException(status_code=404, detail="Labor rate not found")
        
    old_price = rate["cost_per_hour"]
    rate["cost_per_hour"] = payload.cost_per_hour
    
    LABOR_RATE_HISTORY.append({
        "id": str(uuid.uuid4()),
        "labor_rate_id": id,
        "old_price": old_price,
        "new_price": payload.cost_per_hour,
        "changed_at": datetime.utcnow().isoformat()
    })
    return rate


@app.get("/api/v1/labor-rates/{id}/history", response_model=List[LaborRateHistoryResponse])
def get_labor_rate_history(id: str):
    return [h for h in LABOR_RATE_HISTORY if h["labor_rate_id"] == id]


@app.put("/api/v1/overhead-config", response_model=OverheadConfigResponse)
def update_overhead_config(payload: OverheadConfigUpdate):
    config = {
        "overhead_type": payload.overhead_type,
        "overhead_value": payload.overhead_value,
        "recorded_at": datetime.utcnow().isoformat()
    }
    OVERHEAD_CONFIG.append(config)
    return config


@app.get("/api/v1/overhead-config", response_model=OverheadConfigResponse)
def get_overhead_config():
    if len(OVERHEAD_CONFIG) == 0:
        return {
            "overhead_type": "FLAT_PER_BATCH",
            "overhead_value": 0.0,
            "recorded_at": datetime.utcnow().isoformat()
        }
    return OVERHEAD_CONFIG[-1]


@app.get("/api/v1/overhead-config/history", response_model=List[OverheadConfigResponse])
def get_overhead_config_history():
    return OVERHEAD_CONFIG


# ==============================================================================
# Recipes Endpoints (MODULE 4)
# ==============================================================================

@app.post("/api/v1/recipes", response_model=RecipeResponse, status_code=201)
def create_recipe(payload: RecipeCreate):
    # Verify labor rate exists
    if not any(r["id"] == payload.labor_rate_id for r in LABOR_RATES):
        raise HTTPException(status_code=400, detail="Labor rate not found")
        
    timestamp = datetime.utcnow().isoformat()
    recipe = {
        "id": str(uuid.uuid4()),
        "recipe_name": payload.recipe_name,
        "batch_size": payload.batch_size,
        "yield_unit": payload.yield_unit,
        "production_time_minutes": payload.production_time_minutes,
        "energy_type": payload.energy_type,
        "labor_rate_id": payload.labor_rate_id,
        "labor_hours": payload.labor_hours,
        "margin_override_percent": payload.margin_override_percent,
        "category": None,
        "status": "DRAFT",
        "source": "MANUAL",
        "version": 1,
        "ingredient_lines": [],
        "sub_recipe_lines": [],
        "packaging_lines": [],
        "created_at": timestamp,
        "updated_at": timestamp
    }
    RECIPES.append(recipe)
    return recipe


@app.get("/api/v1/recipes", response_model=List[RecipeResponse])
def list_recipes(
    search: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: str = "asc"
):
    recipes = RECIPES
    if search:
        recipes = [r for r in recipes if search.lower() in r["recipe_name"].lower()]
    if category:
        recipes = [r for r in recipes if r["category"] == category]
    if status:
        recipes = [r for r in recipes if r["status"] == status]
        
    if sort_by == "cost_per_unit":
        # Calculate cost_per_unit live for sorting
        def get_cost(r):
            # Fetch simple breakdown
            bd = get_recipe_cost_breakdown(r["id"])
            return bd["cost_per_unit"]
        reverse = (sort_order.lower() == "desc")
        recipes.sort(key=get_cost, reverse=reverse)
    elif sort_by == "updated_at":
        reverse = (sort_order.lower() == "desc")
        recipes.sort(key=lambda x: x["updated_at"], reverse=reverse)
        
    return recipes


@app.get("/api/v1/recipes/{id}", response_model=RecipeResponse)
def get_recipe(id: str):
    for r in RECIPES:
        if r["id"] == id:
            return r
    raise HTTPException(status_code=404, detail="Recipe not found")


@app.put("/api/v1/recipes/{id}", response_model=RecipeResponse)
def update_recipe(id: str, payload: RecipeUpdate):
    recipe = None
    for r in RECIPES:
        if r["id"] == id:
            recipe = r
            break
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    if payload.recipe_name:
        recipe["recipe_name"] = payload.recipe_name
    if payload.batch_size is not None:
        recipe["batch_size"] = payload.batch_size
    if payload.yield_unit:
        recipe["yield_unit"] = payload.yield_unit
    if payload.production_time_minutes is not None:
        recipe["production_time_minutes"] = payload.production_time_minutes
    if payload.energy_type:
        recipe["energy_type"] = payload.energy_type
    if payload.labor_rate_id:
        recipe["labor_rate_id"] = payload.labor_rate_id
    if payload.labor_hours is not None:
        recipe["labor_hours"] = payload.labor_hours
    if payload.margin_override_percent is not None:
        recipe["margin_override_percent"] = payload.margin_override_percent
    if payload.category is not None:
        recipe["category"] = payload.category
        
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return recipe


@app.delete("/api/v1/recipes/{id}")
def archive_recipe(id: str):
    recipe = None
    for r in RECIPES:
        if r["id"] == id:
            recipe = r
            break
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    recipe["status"] = "ARCHIVED"
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return {"message": "Recipe archived successfully", "status": "ARCHIVED"}


@app.post("/api/v1/recipes/{id}/ingredient-lines", response_model=RecipeIngredientLineResponse, status_code=201)
def add_recipe_ingredient_line(id: str, payload: RecipeIngredientLineCreate):
    recipe = None
    for r in RECIPES:
        if r["id"] == id:
            recipe = r
            break
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    ingredient = None
    for i in INGREDIENTS:
        if i["id"] == payload.ingredient_id and i["is_active"]:
            ingredient = i
            break
    if not ingredient:
        raise HTTPException(status_code=400, detail="Active ingredient not found")
        
    cost_per_base_unit = ingredient["cost_per_base_unit"]
    line_total_cost = payload.quantity_in_base_unit * cost_per_base_unit
    
    line = {
        "id": str(uuid.uuid4()),
        "ingredient_id": payload.ingredient_id,
        "quantity_in_base_unit": payload.quantity_in_base_unit,
        "cost_per_base_unit": cost_per_base_unit,
        "line_total_cost": round(line_total_cost, 6)
    }
    recipe.setdefault("ingredient_lines", []).append(line)
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return line


@app.delete("/api/v1/recipes/{id}/ingredient-lines/{line_id}", status_code=200)
def delete_recipe_ingredient_line(id: str, line_id: str):
    recipe = next((r for r in RECIPES if r["id"] == id), None)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    lines = recipe.setdefault("ingredient_lines", [])
    idx = next((i for i, l in enumerate(lines) if l["id"] == line_id), -1)
    if idx != -1:
        lines.pop(idx)
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return {"message": "Line deleted"}


@app.post("/api/v1/recipes/{id}/sub-recipe-lines", response_model=RecipeSubRecipeLineResponse, status_code=201)
def add_recipe_sub_recipe_line(id: str, payload: RecipeSubRecipeLineCreate):
    if id == payload.sub_recipe_id:
        raise HTTPException(status_code=400, detail="A recipe cannot reference itself as a sub-recipe")
        
    recipe = next((r for r in RECIPES if r["id"] == id), None)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    sub_recipe = next((r for r in RECIPES if r["id"] == payload.sub_recipe_id), None)
    if not sub_recipe:
        raise HTTPException(status_code=400, detail="Sub-recipe not found")
    if sub_recipe["status"] != "ACTIVE":
        raise HTTPException(status_code=400, detail="Sub-recipe must be ACTIVE")
        
    # Calculate live sub-recipe unit cost
    sub_bd = get_recipe_cost_breakdown(payload.sub_recipe_id)
    cost_per_unit = sub_bd["cost_per_unit"]
    line_total_cost = payload.quantity * cost_per_unit
    
    line = {
        "id": str(uuid.uuid4()),
        "sub_recipe_id": payload.sub_recipe_id,
        "quantity": payload.quantity,
        "cost_per_unit": cost_per_unit,
        "line_total_cost": round(line_total_cost, 6)
    }
    recipe.setdefault("sub_recipe_lines", []).append(line)
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return line


@app.post("/api/v1/recipes/{id}/packaging-lines", response_model=RecipePackagingLineResponse, status_code=201)
def add_recipe_packaging_line(id: str, payload: RecipePackagingLineCreate):
    recipe = next((r for r in RECIPES if r["id"] == id), None)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    unit_cost = Decimal("0.0")
    if payload.packaging_item_id:
        item = next((p for p in PACKAGING_ITEMS if p["id"] == payload.packaging_item_id and p["is_active"]), None)
        if not item:
            raise HTTPException(status_code=400, detail="Active packaging item not found")
        unit_cost = Decimal(str(item["unit_cost"]))
    elif payload.packaging_kit_id:
        # Load kit total cost
        kit = next((k for k in PACKAGING_KITS if k["id"] == payload.packaging_kit_id and k["is_active"]), None)
        if not kit:
            raise HTTPException(status_code=400, detail="Active packaging kit not found")
        # Kit total_cost recalculated dynamically
        total = Decimal("0.0")
        for line in kit["lines"]:
            item = next(p for p in PACKAGING_ITEMS if p["id"] == line["packaging_item_id"])
            total += Decimal(str(item["unit_cost"])) * Decimal(str(line["quantity"]))
        unit_cost = total
    else:
        raise HTTPException(status_code=400, detail="Must specify packaging item or kit id")
        
    line_total = Decimal(str(payload.quantity)) * unit_cost
    line = {
        "id": str(uuid.uuid4()),
        "packaging_item_id": payload.packaging_item_id,
        "packaging_kit_id": payload.packaging_kit_id,
        "quantity": payload.quantity,
        "unit_cost": float(unit_cost),
        "line_total": float(line_total)
    }
    recipe.setdefault("packaging_lines", []).append(line)
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return line


@app.put("/api/v1/recipes/{id}/publish", response_model=RecipeResponse)
def publish_recipe(id: str):
    recipe = next((r for r in RECIPES if r["id"] == id), None)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    has_ing_lines = len(recipe.setdefault("ingredient_lines", [])) > 0
    has_sub_lines = len(recipe.setdefault("sub_recipe_lines", [])) > 0
    if not (has_ing_lines or has_sub_lines):
        raise HTTPException(
            status_code=400,
            detail="A recipe must have at least one ingredient line or sub-recipe line to be activated"
        )
        
    recipe["status"] = "ACTIVE"
    recipe["updated_at"] = datetime.utcnow().isoformat()
    return recipe


@app.post("/api/v1/recipes/{id}/duplicate", response_model=RecipeResponse, status_code=201)
def duplicate_recipe(id: str):
    original = next((r for r in RECIPES if r["id"] == id), None)
    if not original:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    timestamp = datetime.utcnow().isoformat()
    
    # Copy lines
    copied_ing_lines = []
    for line in original.setdefault("ingredient_lines", []):
        copied_ing_lines.append({
            "id": str(uuid.uuid4()),
            "ingredient_id": line["ingredient_id"],
            "quantity_in_base_unit": line["quantity_in_base_unit"],
            "cost_per_base_unit": line["cost_per_base_unit"],
            "line_total_cost": line["line_total_cost"],
            "cost_snapshot": line.get("cost_snapshot")
        })
        
    copied_sub_lines = []
    for line in original.setdefault("sub_recipe_lines", []):
        copied_sub_lines.append({
            "id": str(uuid.uuid4()),
            "sub_recipe_id": line["sub_recipe_id"],
            "quantity": line["quantity"],
            "cost_per_unit": line["cost_per_unit"],
            "line_total_cost": line["line_total_cost"],
            "cost_snapshot": line.get("cost_snapshot")
        })
        
    copied_pack_lines = []
    for line in original.setdefault("packaging_lines", []):
        copied_pack_lines.append({
            "id": str(uuid.uuid4()),
            "packaging_item_id": line.get("packaging_item_id"),
            "packaging_kit_id": line.get("packaging_kit_id"),
            "quantity": line["quantity"],
            "unit_cost": line["unit_cost"],
            "line_total": line["line_total"],
            "cost_snapshot": line.get("cost_snapshot")
        })
        
    copied_recipe = {
        "id": str(uuid.uuid4()),
        "recipe_name": f"{original['recipe_name']} — Copy",
        "batch_size": original["batch_size"],
        "yield_unit": original["yield_unit"],
        "production_time_minutes": original["production_time_minutes"],
        "energy_type": original["energy_type"],
        "labor_rate_id": original["labor_rate_id"],
        "labor_hours": original["labor_hours"],
        "margin_override_percent": original["margin_override_percent"],
        "category": original["category"],
        "status": "DRAFT",
        "source": "MANUAL",
        "version": 1,
        "ingredient_lines": copied_ing_lines,
        "sub_recipe_lines": copied_sub_lines,
        "packaging_lines": copied_pack_lines,
        "created_at": timestamp,
        "updated_at": timestamp
    }
    RECIPES.append(copied_recipe)
    return copied_recipe


@app.post("/api/v1/recipes/{id}/new-version", response_model=RecipeResponse, status_code=201)
def save_recipe_new_version(id: str):
    original = next((r for r in RECIPES if r["id"] == id), None)
    if not original:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    if original["status"] != "ACTIVE":
        raise HTTPException(status_code=400, detail="Cannot save a new version of a DRAFT recipe")
        
    timestamp = datetime.utcnow().isoformat()
    
    # 1. Archive version 1
    original["status"] = "ARCHIVED"
    original["updated_at"] = timestamp
    
    # 2. Lock snapshots on old lines
    for line in original["ingredient_lines"]:
        ing = next(i for i in INGREDIENTS if i["id"] == line["ingredient_id"])
        line["cost_snapshot"] = ing["cost_per_base_unit"]
        
    for line in original["sub_recipe_lines"]:
        sub_bd = get_recipe_cost_breakdown(line["sub_recipe_id"])
        line["cost_snapshot"] = sub_bd["cost_per_unit"]
        
    for line in original["packaging_lines"]:
        if line.get("packaging_item_id"):
            item = next(p for p in PACKAGING_ITEMS if p["id"] == line["packaging_item_id"])
            line["cost_snapshot"] = item["unit_cost"]
        elif line.get("packaging_kit_id"):
            kit = next(k for k in PACKAGING_KITS if k["id"] == line["packaging_kit_id"])
            total = Decimal("0.0")
            for kline in kit["lines"]:
                item = next(p for p in PACKAGING_ITEMS if p["id"] == kline["packaging_item_id"])
                total += Decimal(str(item["unit_cost"])) * Decimal(str(kline["quantity"]))
            line["cost_snapshot"] = float(total)
            
    # 3. Create Version 2 (ACTIVE)
    v2_recipe = {
        "id": str(uuid.uuid4()),
        "recipe_name": original["recipe_name"],
        "batch_size": original["batch_size"],
        "yield_unit": original["yield_unit"],
        "production_time_minutes": original["production_time_minutes"],
        "energy_type": original["energy_type"],
        "labor_rate_id": original["labor_rate_id"],
        "labor_hours": original["labor_hours"],
        "margin_override_percent": original["margin_override_percent"],
        "category": original["category"],
        "status": "ACTIVE",
        "source": "MANUAL",
        "version": original["version"] + 1,
        "ingredient_lines": [line.copy() for line in original["ingredient_lines"]],
        "sub_recipe_lines": [line.copy() for line in original["sub_recipe_lines"]],
        "packaging_lines": [line.copy() for line in original["packaging_lines"]],
        "created_at": timestamp,
        "updated_at": timestamp
    }
    RECIPES.append(v2_recipe)
    return v2_recipe


@app.get("/api/v1/recipes/{id}/cost-breakdown")
def get_recipe_cost_breakdown(id: str):
    recipe = next((r for r in RECIPES if r["id"] == id), None)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
        
    is_live = (recipe["status"] == "DRAFT")
    
    # 1. Raw Materials Cost
    raw_material_cost = Decimal("0.0")
    for line in recipe.setdefault("ingredient_lines", []):
        if is_live or "cost_snapshot" not in line or line["cost_snapshot"] is None:
            ing = next(i for i in INGREDIENTS if i["id"] == line["ingredient_id"])
            cost = Decimal(str(line["quantity_in_base_unit"])) * Decimal(str(ing["cost_per_base_unit"]))
        else:
            cost = Decimal(str(line["quantity_in_base_unit"])) * Decimal(str(line["cost_snapshot"]))
        raw_material_cost += cost
        
    # 2. Sub-recipes Cost
    sub_recipe_cost = Decimal("0.0")
    for line in recipe.setdefault("sub_recipe_lines", []):
        if is_live or "cost_snapshot" not in line or line["cost_snapshot"] is None:
            sub_bd = get_recipe_cost_breakdown(line["sub_recipe_id"])
            cost = Decimal(str(line["quantity"])) * Decimal(str(sub_bd["cost_per_unit"]))
        else:
            cost = Decimal(str(line["quantity"])) * Decimal(str(line["cost_snapshot"]))
        sub_recipe_cost += cost
        
    # 3. Packaging Cost
    packaging_cost = Decimal("0.0")
    for line in recipe.setdefault("packaging_lines", []):
        if is_live or "cost_snapshot" not in line or line["cost_snapshot"] is None:
            if line.get("packaging_item_id"):
                item = next(p for p in PACKAGING_ITEMS if p["id"] == line["packaging_item_id"])
                unit_cost = Decimal(str(item["unit_cost"]))
            elif line.get("packaging_kit_id"):
                kit = next(k for k in PACKAGING_KITS if k["id"] == line["packaging_kit_id"])
                total = Decimal("0.0")
                for kline in kit["lines"]:
                    item = next(p for p in PACKAGING_ITEMS if p["id"] == kline["packaging_item_id"])
                    total += Decimal(str(item["unit_cost"])) * Decimal(str(kline["quantity"]))
                unit_cost = total
            cost = Decimal(str(line["quantity"])) * unit_cost
        else:
            cost = Decimal(str(line["quantity"])) * Decimal(str(line["cost_snapshot"]))
        packaging_cost += cost
        
    # 4. Energy cost
    electricity_cost = Decimal("0.0")
    gas_cost = Decimal("0.0")
    
    current_rates = get_energy_rates()
    prod_hours = Decimal(str(recipe["production_time_minutes"])) / Decimal("60.0")
    
    energy_type = recipe["energy_type"]
    if energy_type in ["ELECTRIC", "BOTH"]:
        electricity_cost = prod_hours * Decimal(str(current_rates.get("electricity_cost_per_hour", 0.0)))
    if energy_type in ["GAS", "BOTH"]:
        gas_cost = prod_hours * Decimal(str(current_rates.get("gas_cost_per_hour", 0.0)))
        
    energy_cost = electricity_cost + gas_cost
    
    # 5. Labor Cost
    labor_cost = Decimal("0.0")
    if recipe["labor_rate_id"]:
        rate = next(r for r in LABOR_RATES if r["id"] == recipe["labor_rate_id"])
        labor_cost = Decimal(str(recipe["labor_hours"])) * Decimal(str(rate["cost_per_hour"]))
        
    # 6. Direct Costs
    direct_costs = raw_material_cost + sub_recipe_cost + packaging_cost + energy_cost + labor_cost
    
    # 7. Overhead Config
    overhead_cost = Decimal("0.0")
    config = get_overhead_config()
    overhead_val = Decimal(str(config.get("overhead_value", 0.0)))
    
    if config.get("overhead_type") == "FLAT_PER_BATCH":
        overhead_cost = overhead_val
    elif config.get("overhead_type") == "PERCENTAGE_OF_DIRECT_COST":
        overhead_cost = direct_costs * (overhead_val / Decimal("100.0"))
        
    # 8. Total Batch Cost
    total_batch_cost = direct_costs + overhead_cost
    
    # 9. Cost per Unit
    cost_per_unit = total_batch_cost / Decimal(str(recipe["batch_size"]))
    cost_per_unit_rounded = cost_per_unit.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    
    # 10. Suggested Retail Price (SRP)
    margin = Decimal(str(SETTINGS.get("default_margin_percent", 200)))
    if recipe.get("margin_override_percent") is not None:
        margin = Decimal(str(recipe["margin_override_percent"]))
        
    srp = cost_per_unit_rounded * (Decimal("1.0") + margin / Decimal("100.0"))
    
    return {
        "raw_material_cost": round_monetary(raw_material_cost),
        "sub_recipe_cost": round_monetary(sub_recipe_cost),
        "packaging_cost": round_monetary(packaging_cost),
        "energy_electricity_cost": round_monetary(electricity_cost),
        "energy_gas_cost": round_monetary(gas_cost),
        "labor_cost": round_monetary(labor_cost),
        "overhead": round_monetary(overhead_cost),
        "total_batch_cost": round_monetary(total_batch_cost),
        "cost_per_unit": round_monetary(cost_per_unit_rounded),
        "suggested_retail_price": round_monetary(srp)
    }


# ==============================================================================
# Settings Endpoints (MODULE 3)
# ==============================================================================

@app.put("/api/v1/settings", response_model=SettingsUpdate)
def update_settings(payload: SettingsUpdate):
    SETTINGS["default_margin_percent"] = Decimal(str(payload.default_margin_percent))
    SETTINGS["currency_symbol"] = payload.currency_symbol
    return payload
