from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import datetime

# ==============================================================================
# Category Schemas
# ==============================================================================

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1)

class CategoryUpdate(BaseModel):
    name: str = Field(..., min_length=1)

class CategoryResponse(BaseModel):
    id: str
    name: str

    class Config:
        from_attributes = True


# ==============================================================================
# Ingredient Schemas
# ==============================================================================

class IngredientCreate(BaseModel):
    name: str = Field(..., min_length=1)
    base_unit: str
    purchase_quantity_in_base_unit: float
    purchase_price: float
    category_id: Optional[str] = None
    notes: Optional[str] = None
    price_source: Optional[str] = "MANUAL"

    @field_validator("base_unit")
    @classmethod
    def validate_base_unit(cls, v: str) -> str:
        if v not in ["GRAM", "MILLILITER"]:
            raise ValueError("base_unit must be GRAM or MILLILITER")
        return v

    @field_validator("purchase_quantity_in_base_unit")
    @classmethod
    def validate_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("purchase_quantity_in_base_unit must be greater than zero")
        return v

    @field_validator("purchase_price")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("purchase_price must be greater than zero")
        return v


class IngredientUpdate(BaseModel):
    name: Optional[str] = None
    base_unit: Optional[str] = None
    purchase_quantity_in_base_unit: Optional[float] = None
    purchase_price: Optional[float] = None
    category_id: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("base_unit")
    @classmethod
    def validate_base_unit(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ["GRAM", "MILLILITER"]:
            raise ValueError("base_unit must be GRAM or MILLILITER")
        return v

    @field_validator("purchase_quantity_in_base_unit")
    @classmethod
    def validate_quantity(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("purchase_quantity_in_base_unit must be greater than zero")
        return v

    @field_validator("purchase_price")
    @classmethod
    def validate_price(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("purchase_price must be greater than zero")
        return v


class IngredientResponse(BaseModel):
    id: str
    name: str
    base_unit: str
    purchase_quantity_in_base_unit: float
    purchase_price: float
    cost_per_base_unit: float
    price_source: str
    is_active: bool
    category_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class PriceHistoryResponse(BaseModel):
    id: str
    ingredient_id: str
    old_price: float
    new_price: float
    price_source: str
    changed_at: str

    class Config:
        from_attributes = True


# ==============================================================================
# Packaging Schemas (MODULE 2)
# ==============================================================================

class PackagingItemCreate(BaseModel):
    name: str = Field(..., min_length=1)
    unit_cost: float
    unit_description: str = Field(..., min_length=1)
    notes: Optional[str] = None

    @field_validator("unit_cost")
    @classmethod
    def validate_cost(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("unit_cost must be greater than zero")
        return v


class PackagingItemUpdate(BaseModel):
    name: Optional[str] = None
    unit_cost: Optional[float] = None
    unit_description: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("unit_cost")
    @classmethod
    def validate_cost(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("unit_cost must be greater than zero")
        return v


class PackagingItemResponse(BaseModel):
    id: str
    name: str
    unit_cost: float
    unit_description: str
    notes: Optional[str] = None
    is_active: bool
    created_at: str
    updated_at: str


class PackagingPriceHistoryResponse(BaseModel):
    id: str
    packaging_item_id: str
    old_price: float
    new_price: float
    changed_at: str


class PackagingKitLineCreate(BaseModel):
    packaging_item_id: str
    quantity: float

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Quantity must be greater than zero")
        return v


class PackagingKitLineResponse(BaseModel):
    packaging_item_id: str
    quantity: float


class PackagingKitCreate(BaseModel):
    name: str = Field(..., min_length=1)
    lines: List[PackagingKitLineCreate]

    @field_validator("lines")
    @classmethod
    def validate_lines(cls, v: List[PackagingKitLineCreate]) -> List[PackagingKitLineCreate]:
        if len(v) == 0:
            raise ValueError("A kit must include at least one packaging item")
        return v


class PackagingKitResponse(BaseModel):
    id: str
    name: str
    total_cost: float
    is_active: bool
    lines: List[PackagingKitLineResponse]


# ==============================================================================
# Utilities & Overhead Schemas (MODULE 3)
# ==============================================================================

class EnergyRatesUpdate(BaseModel):
    electricity_cost_per_hour: float
    gas_cost_per_hour: float

    @field_validator("electricity_cost_per_hour", "gas_cost_per_hour")
    @classmethod
    def validate_rates(cls, v: float) -> float:
        if v < 0:
            raise ValueError("cost must be zero or greater")
        return v


class EnergyRatesResponse(BaseModel):
    electricity_cost_per_hour: float
    gas_cost_per_hour: float
    recorded_at: str


class LaborRateUpdate(BaseModel):
    cost_per_hour: float

    @field_validator("cost_per_hour")
    @classmethod
    def validate_cost(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("cost_per_hour must be greater than zero")
        return v


class LaborRateHistoryResponse(BaseModel):
    id: str
    labor_rate_id: str
    old_price: float
    new_price: float
    changed_at: str


class OverheadConfigUpdate(BaseModel):
    overhead_type: str
    overhead_value: float

    @field_validator("overhead_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in ["FLAT_PER_BATCH", "PERCENTAGE_OF_DIRECT_COST"]:
            raise ValueError("overhead_type must be FLAT_PER_BATCH or PERCENTAGE_OF_DIRECT_COST")
        return v

    @field_validator("overhead_value")
    @classmethod
    def validate_value(cls, v: float) -> float:
        if v < 0:
            raise ValueError("overhead_value must be zero or greater")
        return v


class OverheadConfigResponse(BaseModel):
    overhead_type: str
    overhead_value: float
    recorded_at: str


# ==============================================================================
# Recipe Schemas (MODULE 4)
# ==============================================================================

class RecipeCreate(BaseModel):
    recipe_name: str
    batch_size: int
    yield_unit: str
    production_time_minutes: float
    energy_type: str
    labor_rate_id: str
    labor_hours: float
    margin_override_percent: Optional[float] = None

    @field_validator("batch_size")
    @classmethod
    def validate_batch_size(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("batch_size must be a positive integer")
        return v

    @field_validator("energy_type")
    @classmethod
    def validate_energy(cls, v: str) -> str:
        if v not in ["ELECTRIC", "GAS", "BOTH", "NONE"]:
            raise ValueError("energy_type must be one of: ELECTRIC, GAS, BOTH, NONE")
        return v


class RecipeUpdate(BaseModel):
    recipe_name: Optional[str] = None
    batch_size: Optional[int] = None
    yield_unit: Optional[str] = None
    production_time_minutes: Optional[float] = None
    energy_type: Optional[str] = None
    labor_rate_id: Optional[str] = None
    labor_hours: Optional[float] = None
    margin_override_percent: Optional[float] = None
    category: Optional[str] = None

    @field_validator("batch_size")
    @classmethod
    def validate_batch_size(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("batch_size must be a positive integer")
        return v

    @field_validator("energy_type")
    @classmethod
    def validate_energy(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ["ELECTRIC", "GAS", "BOTH", "NONE"]:
            raise ValueError("energy_type must be one of: ELECTRIC, GAS, BOTH, NONE")
        return v


class RecipeResponse(BaseModel):
    id: str
    recipe_name: str
    batch_size: int
    yield_unit: str
    production_time_minutes: float
    energy_type: str
    labor_rate_id: str
    labor_hours: float
    status: str
    source: str
    margin_override_percent: Optional[float] = None
    category: Optional[str] = None
    version: int = 1
    created_at: str
    updated_at: str


class RecipeIngredientLineCreate(BaseModel):
    ingredient_id: str
    quantity_in_base_unit: float

    @field_validator("quantity_in_base_unit")
    @classmethod
    def validate_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("quantity must be greater than zero")
        return v


class RecipeIngredientLineResponse(BaseModel):
    id: str
    ingredient_id: str
    quantity_in_base_unit: float
    cost_per_base_unit: float
    line_total_cost: float


class RecipeSubRecipeLineCreate(BaseModel):
    sub_recipe_id: str
    quantity: float

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("quantity must be greater than zero")
        return v


class RecipeSubRecipeLineResponse(BaseModel):
    id: str
    sub_recipe_id: str
    quantity: float
    cost_per_unit: float
    line_total_cost: float


class RecipePackagingLineCreate(BaseModel):
    packaging_item_id: Optional[str] = None
    packaging_kit_id: Optional[str] = None
    quantity: float

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("quantity must be greater than zero")
        return v


class RecipePackagingLineResponse(BaseModel):
    id: str
    packaging_item_id: Optional[str] = None
    packaging_kit_id: Optional[str] = None
    quantity: float
    unit_cost: float
    line_total: float


# ==============================================================================
# Labor Rate & App Settings Schemas
# ==============================================================================

class LaborRateCreate(BaseModel):
    rate_name: str
    cost_per_hour: float

    @field_validator("cost_per_hour")
    @classmethod
    def validate_cost(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("cost_per_hour must be greater than zero")
        return v


class LaborRateResponse(BaseModel):
    id: str
    rate_name: str
    cost_per_hour: float


class SettingsUpdate(BaseModel):
    default_margin_percent: float
    currency_symbol: str

    @field_validator("default_margin_percent")
    @classmethod
    def validate_margin(cls, v: float) -> float:
        if v < 0:
            raise ValueError("default_margin_percent must be zero or greater")
        return v
