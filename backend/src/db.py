from decimal import Decimal

# In-memory storage tables
CATEGORIES = []
INGREDIENTS = []
PRICE_HISTORY = []
LABOR_RATES = []
RECIPES = []
SETTINGS = {
    "default_margin_percent": Decimal("200"),
    "currency_symbol": "$"
}

PACKAGING_ITEMS = []
PACKAGING_PRICE_HISTORY = []
PACKAGING_KITS = []
ENERGY_RATES = []
OVERHEAD_CONFIG = []
LABOR_RATE_HISTORY = []

def reset_db():
    """Helper function to reset database between tests if needed."""
    global CATEGORIES, INGREDIENTS, PRICE_HISTORY, LABOR_RATES, RECIPES, SETTINGS
    global PACKAGING_ITEMS, PACKAGING_PRICE_HISTORY, PACKAGING_KITS, ENERGY_RATES, OVERHEAD_CONFIG, LABOR_RATE_HISTORY
    CATEGORIES.clear()
    INGREDIENTS.clear()
    PRICE_HISTORY.clear()
    LABOR_RATES.clear()
    RECIPES.clear()
    PACKAGING_ITEMS.clear()
    PACKAGING_PRICE_HISTORY.clear()
    PACKAGING_KITS.clear()
    ENERGY_RATES.clear()
    OVERHEAD_CONFIG.clear()
    LABOR_RATE_HISTORY.clear()
    SETTINGS.clear()
    SETTINGS.update({
        "default_margin_percent": Decimal("200"),
        "currency_symbol": "$"
    })
