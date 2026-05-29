# Product Requirements Document (PRD)
## Gastronomic Business Management App — Sprint 1 (Rev. 3)
### Core Database Schema & Basic Costing Engine

---

> [!IMPORTANT]
> **Scope Boundary**: This PRD covers Sprint 1 exclusively. References to future sprints are noted as **[Future]** to guide schema design decisions without implementing them now.

---

> [!NOTE]
> **Resolved Decision — Purchase Price Source (Option B selected)**: Ingredient prices are entered **manually** by the owner in Sprint 1. The system stores a `price_source` field (default: `MANUAL`) so that Sprint 2 can introduce API-sourced prices without a destructive migration. The ingredient form displays a standard price field; no "Fetch Price" button is built in Sprint 1.

---

## 1. Executive Summary

**Product Name**: GastroManager (working title)
**Business Context**: A bakery/kitchen startup needs a web application to calculate the true cost of every product it produces. Currently, costing is done manually on spreadsheets, which is error-prone, time-consuming, and impossible to scale.

**Sprint 1 Goal**: Establish the foundational data layer and a reliable costing engine that gives the owner a precise, real-time cost breakdown for any recipe — factoring in raw material costs per gram or milliliter, sub-recipe costs, packaging, energy consumption, and labor.

**Primary Persona**: **The Owner/Manager** — a single operator who manages procurement, recipes, and pricing. They are not a developer; the UI must be intuitive and require no technical knowledge.

**Secondary Persona (future)**: Kitchen Staff — will interact primarily in Sprint 3 (Order Management) and Sprint 4 (AI Chat). Schema decisions made in Sprint 1 must accommodate them.

---

## 2. Problem Statement

| Pain Point | Current State | Desired State |
|---|---|---|
| Recipe costing | Manual Excel calculation | Automated, real-time cost per unit |
| Ingredient prices | Manually tracked; always outdated | Centralized; propagates to all recipes on update |
| Sub-recipe reuse | Each product re-enters shared preparations | Sub-recipes (e.g., a sponge cake) are entered once and reused |
| Packaging costs | Often ignored or estimated | Explicitly tracked and included in product cost |
| Energy & labor costs | Ignored or lumped in as a flat fee | Applied at the recipe level via hourly rates |
| Scalability | One spreadsheet per product | Single source of truth for all products |

---

## 3. Roles & Actors

| Role | Description | Sprint 1 Access |
|---|---|---|
| **Owner/Manager** | Full access — manages all master data and recipes | Full CRUD on all modules |
| **Admin** | System configuration — same as Owner for Sprint 1 | Full CRUD on all modules |
| *Kitchen Staff* | [Future — Sprint 3] Order fulfillment | Read-only on recipes |
| *External System* | [Sprint 2] Market price API — writes ingredient prices | Write access to ingredient prices |

---

## 4. Module Breakdown

---

### MODULE 1 — Raw Materials (Ingredients)

#### 1.1 Overview
The Ingredients module is the **backbone of the entire costing system**. Every ingredient is stored as a master record. The system uses a single, simple unit model: **GRAMS for solids** and **MILLILITERS for liquids**. There is no conversion factor — the owner registers how much an ingredient costs per gram or per milliliter, directly.

Prices are entered manually in Sprint 1. The `price_source` field (default: `MANUAL`) is included in the schema so that Sprint 2's API integration can populate it with `API` without a destructive migration.

#### 1.2 Key Concepts
- **Base Unit**: `GRAM` for all solids; `MILLILITER` for all liquids. Chosen once when creating the ingredient.
- **Cost per Base Unit**: `purchase_price / purchase_quantity_in_base_unit`. Derived automatically.
- **Price Source**: Tracks whether the price was entered manually (`MANUAL`) or fetched from the market API (`API` — Sprint 2).

#### 1.3 User Stories

---

**US-RM-01 — Add a New Ingredient**
> *As an Owner, I want to add a new ingredient to the system by specifying its name, base unit, purchase quantity, and purchase price, so that I have a reliable cost-per-gram or cost-per-milliliter reference for recipe building.*

**Acceptance Criteria:**
- [ ] The form requires: `name`, `base_unit` (radio: `GRAM` | `MILLILITER`), `purchase_quantity_in_base_unit` (e.g., `1000` g for a 1 kg bag), `purchase_price` (decimal, required).
- [ ] `cost_per_base_unit` is auto-calculated and displayed: `purchase_price / purchase_quantity_in_base_unit`.
- [ ] `price_source` is automatically set to `MANUAL` for all Sprint 1 entries (not shown to the user; reserved for Sprint 2).
- [ ] Ingredient names must be unique (case-insensitive) within the system.
- [ ] Optional fields: `category` (from the managed category list), `notes`.
- [ ] The system timestamps `created_at` and `updated_at` on every record.

---

**US-RM-02 — View the Ingredient Catalog**
> *As an Owner, I want to see a searchable and filterable list of all my ingredients with their current cost per base unit, so that I can quickly audit my input costs at any time.*

**Acceptance Criteria:**
- [ ] The ingredient list displays: `name`, `category`, `base_unit`, `purchase_quantity_in_base_unit`, `purchase_price`, `cost_per_base_unit`, `last updated`.
- [ ] The list is searchable by ingredient name.
- [ ] The list is filterable by category.
- [ ] The list is sortable by name, cost per base unit, and last updated date.
- [ ] Pagination is supported (default 20 records per page).

---

**US-RM-03 — Update an Ingredient's Price**
> *As an Owner, I want to update the purchase price of an existing ingredient, so that all recipes using that ingredient immediately reflect the new cost without manual recalculation.*

**Acceptance Criteria:**
- [ ] Editing an ingredient's `purchase_price` or `purchase_quantity_in_base_unit` triggers automatic recalculation of `cost_per_base_unit`.
- [ ] A `price_history` table logs every price change with `ingredient_id`, `old_price`, `new_price`, `price_source`, `changed_at`, and `changed_by`. *(Critical for Sprint 2's automated alert feature.)*
- [ ] The change is reflected immediately on all recipe cost summaries that include this ingredient.
- [ ] A confirmation dialog is shown before saving, displaying: *"This price change will affect X recipes."*

---

**US-RM-04 — Soft-Delete an Ingredient**
> *As an Owner, I want to deactivate an ingredient that I no longer use, so that it no longer appears in active lookups but its historical cost data is preserved for past recipe records.*

**Acceptance Criteria:**
- [ ] Deleting an ingredient performs a **soft delete** (sets `is_active = false`); no hard deletes are permitted.
- [ ] Inactive ingredients do not appear in recipe ingredient search dropdowns.
- [ ] A warning is shown if the ingredient is used in one or more active recipes: *"This ingredient is used in X recipes. Deactivating it will mark those recipe lines as using an inactive ingredient."*
- [ ] An "Archived Ingredients" view allows the owner to see and restore deactivated ingredients.

---

**US-RM-05 — Categorize Ingredients**
> *As an Owner, I want to assign a category to each ingredient (e.g., Flour & Grains, Dairy, Fats & Oils, Sweeteners, Flavorings, Liquids), so that I can filter my catalog and analyze cost by ingredient type.*

**Acceptance Criteria:**
- [ ] A `category` field is available on the ingredient form (user-managed list).
- [ ] The ingredient list can be filtered by category.
- [ ] Categories are user-managed: the Owner can create, rename, and delete categories. A category cannot be deleted if any active ingredient uses it.

---

### MODULE 2 — Packaging

#### 2.1 Overview
Packaging is tracked as a separate cost center from ingredients. A product may have one primary container and optional secondary packaging (labels, bags, ribbons). Each packaging item has a unit cost and is linked to a recipe in the costing engine.

#### 2.2 Key Concepts
- **Packaging Item**: A physical container or wrapping material with a name and cost per unit.
- **Packaging Kit**: An optional grouping of packaging items that together form the complete packaging for a product (e.g., "Cookie Box Kit" = 1 box + 1 label + 1 ribbon).

#### 2.3 User Stories

---

**US-PK-01 — Add a Packaging Item**
> *As an Owner, I want to register a packaging item (e.g., a 500g kraft box) with its unit cost, so that packaging costs are explicitly captured and not estimated.*

**Acceptance Criteria:**
- [ ] The form requires: `name`, `unit_cost`, `unit_description` (e.g., "per box", "per sheet of 100 labels").
- [ ] Optional fields: `notes`.
- [ ] `unit_cost` is entered directly by the owner (packaging prices are not API-sourced).
- [ ] Packaging items support soft delete (`is_active`), same behavior as ingredients.
- [ ] Timestamps `created_at` and `updated_at` are recorded.

---

**US-PK-02 — View the Packaging Catalog**
> *As an Owner, I want to see a list of all my packaging items with their unit costs, so that I can manage and audit packaging expenses separately from food ingredients.*

**Acceptance Criteria:**
- [ ] List displays: `name`, `unit_cost`, `unit_description`, `last updated`.
- [ ] Searchable by name and sortable by name and unit cost.

---

**US-PK-03 — Update a Packaging Item's Cost**
> *As an Owner, I want to update the unit cost of a packaging item, so that the final product cost recalculates automatically without manual intervention.*

**Acceptance Criteria:**
- [ ] Editing `unit_cost` triggers recalculation of all recipes that include this packaging item.
- [ ] A `packaging_price_history` table logs changes (same structure as ingredient price history).
- [ ] A confirmation dialog shows how many recipes are impacted.

---

**US-PK-04 — Deactivate a Packaging Item**
> *As an Owner, I want to deactivate a packaging item I no longer use, so that it is removed from future recipe creation without losing historical costing data.*

**Acceptance Criteria:**
- [ ] Soft delete behavior mirrors ingredients (US-RM-04).
- [ ] A warning is shown if the item is actively used in any recipe.

---

**US-PK-05 — Create a Packaging Kit**
> *As an Owner, I want to group individual packaging items into a named kit (e.g., "Celebration Cake Kit = box + base + ribbon"), so that I can assign a complete packaging cost to a recipe in one step.*

**Acceptance Criteria:**
- [ ] A kit has a `name` and one or more `packaging_items`, each with a `quantity`.
- [ ] The kit's `total_cost` is auto-calculated as `Σ (item.unit_cost × quantity)`.
- [ ] A kit can be assigned to a recipe as a single packaging line item.
- [ ] Editing a kit recalculates its total and propagates to all recipes using it.

---

### MODULE 3 — Utilities & Overhead

#### 3.1 Overview
This module captures the indirect costs of production: electricity, gas, and labor. The owner enters a **direct hourly cost** for each utility type — no equipment profiles or per-step calculations are required. Costs are applied at the recipe level based on estimated production time and labor hours.

#### 3.2 Key Concepts
- **Hourly Energy Cost**: A single dollar amount per hour for electricity and a single dollar amount per hour for gas. Entered directly by the owner from their utility bill.
- **Labor Rate**: An hourly cost for human labor.
- **Overhead Rate** *(optional)*: A flat or percentage-based overhead to cover miscellaneous indirect costs (rent apportionment, water, etc.).

#### 3.3 User Stories

---

**US-UT-01 — Configure Hourly Energy Rates**
> *As an Owner, I want to enter my electricity cost per hour and my gas cost per hour directly, so that the system can calculate the energy cost of any recipe based on how long production takes.*

**Acceptance Criteria:**
- [ ] A "Utility Rates" configuration screen (in Settings) allows entry of:
  - `electricity_cost_per_hour` (decimal, required) — the owner reads this from their utility bill.
  - `gas_cost_per_hour` (decimal, required).
- [ ] The most recently saved rates are used for all new cost calculations.
- [ ] A history of past rate entries is retained (an `energy_rate_history` table) for accurate historical recipe costing.

---

**US-UT-02 — Configure Labor Rates**
> *As an Owner, I want to define one or more labor rates (e.g., "Owner Rate", "Employee Rate") with a cost per hour, so that the human time invested in producing a recipe is accurately costed.*

**Acceptance Criteria:**
- [ ] A "Labor Rates" configuration screen allows entry of: `rate_name`, `cost_per_hour`.
- [ ] Multiple rates can coexist (e.g., the owner's opportunity cost differs from an employee's wage).
- [ ] Rate history is preserved (a `labor_rate_history` table).
- [ ] A recipe references one labor rate and specifies a `labor_hours` field.

---

**US-UT-03 — Configure an Overhead Rate**
> *As an Owner, I want to define an overhead rate (either a flat amount per batch or a percentage of total direct costs), so that indirect costs like rent and water are distributed across all products.*

**Acceptance Criteria:**
- [ ] The overhead configuration accepts: `overhead_type` (enum: `FLAT_PER_BATCH`, `PERCENTAGE_OF_DIRECT_COST`), `overhead_value` (decimal).
- [ ] If `FLAT_PER_BATCH`, the value is added once to each recipe's total cost.
- [ ] If `PERCENTAGE_OF_DIRECT_COST`, the value is applied as a percentage on top of `(ingredients + sub-recipes + packaging + energy + labor)`.
- [ ] Overhead is optional (defaults to 0 if not configured).
- [ ] Overhead history is preserved for auditability.

---

### MODULE 4 — Recipe Costing Engine

#### 4.1 Overview
The Recipe Costing Engine assembles all master data from Modules 1–3 into a structured recipe and produces a deterministic, itemized cost breakdown. The owner defines a recipe by listing its ingredients and/or sub-recipes, assigning packaging, and specifying the total production time and labor. No per-step breakdown is required.

#### 4.2 Key Concepts
- **Recipe**: A named production formula that yields a defined number of units (the "batch size").
- **Ingredient Line**: One ingredient + quantity (in base units: grams or milliliters).
- **Sub-Recipe Line**: A reference to another `ACTIVE` recipe in the system, with a quantity expressed as a number of units of that sub-recipe. For example, a "Birthday Cake" recipe may include `2 units` of "Sponge Cake" and `1 unit` of "Cream Cheese Filling". The costing engine uses the sub-recipe's `cost_per_unit` to price the line.
- **Production Time**: Total estimated time in minutes to produce one batch. Drives energy cost calculation.
- **Energy Type**: Whether the recipe uses electricity, gas, or both. Determines which hourly rate is applied.
- **Labor Hours**: Total human-hours required per batch. Applied against the selected labor rate.
- **Cost Breakdown**: An itemized summary — ingredients, sub-recipes, packaging, energy, labor, overhead, total batch cost, and cost per unit.
- **Suggested Retail Price (SRP)**: Auto-calculated from cost per unit using a configurable margin target.

#### 4.3 User Stories

---

**US-RE-01 — Create a New Recipe**
> *As an Owner, I want to create a new recipe by giving it a name, a batch size, a yield unit, and its basic production parameters, so that I have a defined formula to attach costs to.*

**Acceptance Criteria:**
- [ ] Required fields: `recipe_name`, `batch_size` (integer, e.g., `12`), `yield_unit` (e.g., "cookies", "loaves").
- [ ] Production parameter fields:
  - `production_time_minutes` (decimal, e.g., `90`) — total time to make one batch.
  - `energy_type` (enum: `ELECTRIC`, `GAS`, `BOTH`, `NONE`) — which utility is consumed.
  - `labor_rate_id` (select from configured Labor Rates).
  - `labor_hours` (decimal, e.g., `1.5`) — total human labor per batch.
- [ ] Optional fields: `description`, `category` (e.g., "Breads", "Pastries", "Cakes").
- [ ] A recipe starts in `DRAFT` status and can be published to `ACTIVE`.
- [ ] Recipes can be soft-deleted (set to `ARCHIVED` status).
- [ ] Timestamps: `created_at`, `updated_at`.
- [ ] *(Schema note for Sprint 4)*: A `source` field (enum: `MANUAL`, `AI_GENERATED`, default `MANUAL`) must be stored but is not editable by the user.

---

**US-RE-02 — Add Ingredients to a Recipe**
> *As an Owner, I want to add individual ingredients to a recipe by specifying the ingredient name and the quantity required in grams or milliliters, so that the system can calculate the total raw material cost of the recipe.*

**Acceptance Criteria:**
- [ ] An ingredient search/autocomplete field (from the active ingredients catalog) is provided.
- [ ] Quantity is entered in the ingredient's `base_unit` (grams or milliliters).
- [ ] For each ingredient line, the system displays: `ingredient name`, `quantity`, `base_unit`, `cost_per_base_unit`, `line_total_cost`.
- [ ] `line_total_cost = quantity × cost_per_base_unit`.
- [ ] The ingredient subtotal updates in real time as lines are added or removed.
- [ ] A recipe may have zero ingredient lines if it is composed entirely of sub-recipes (see US-RE-02b), but at least one ingredient line **or** one sub-recipe line is required to activate a recipe.

---

**US-RE-02b — Add Sub-Recipes to a Recipe**
> *As an Owner, I want to add other pre-built recipes as components of a new recipe — specifying how many units of each sub-recipe are needed — so that I can build composite products (e.g., a Birthday Cake that uses a Sponge Cake and a Cream Cheese Filling) without re-entering shared preparation costs.*

**Acceptance Criteria:**
- [ ] A "Sub-Recipes" section on the recipe form allows the owner to search and select any `ACTIVE` recipe from the catalog.
- [ ] For each sub-recipe line, the owner enters a `quantity` (decimal, e.g., `1`, `0.5`) representing the number of complete units of that sub-recipe consumed.
- [ ] For each sub-recipe line, the system displays: `sub-recipe name`, `quantity`, `cost_per_unit` (live, from the sub-recipe's current cost breakdown), `line_total_cost`.
- [ ] `line_total_cost = quantity × sub_recipe.cost_per_unit`.
- [ ] The sub-recipe cost subtotal updates in real time.
- [ ] A recipe **cannot** reference itself as a sub-recipe (direct circular reference is blocked at the API level).
- [ ] A recipe **cannot** include a sub-recipe that is in `DRAFT` or `ARCHIVED` status.
- [ ] When a sub-recipe's cost changes (due to ingredient price updates), all parent recipes that reference it will reflect the updated cost on their next cost breakdown view (live DRAFT recipes) or remain locked at the snapshot value (versioned ACTIVE recipes).

---

**US-RE-03 — Add Packaging to a Recipe**
> *As an Owner, I want to assign packaging items or a packaging kit to a recipe with a quantity, so that packaging costs are included in the final product cost.*

**Acceptance Criteria:**
- [ ] The recipe form has a "Packaging" section where individual items or kits can be selected.
- [ ] Each packaging line specifies: `packaging_item_or_kit`, `quantity`, `unit_cost`, `line_total`.
- [ ] `line_total = unit_cost × quantity`.
- [ ] Packaging is optional; a recipe may have no packaging cost.
- [ ] The packaging section shows a subtotal.

---

**US-RE-04 — View the Recipe Cost Breakdown**
> *As an Owner, I want to see a full, itemized cost breakdown for any recipe, so that I know the exact cost to produce one batch and one unit, and can make confident pricing decisions.*

**Acceptance Criteria:**
- [ ] The cost breakdown displays:

| Cost Category | Calculation |
|---|---|
| **Raw Materials** | Each ingredient line + subtotal |
| **Sub-Recipes** | Each sub-recipe line (`quantity × sub_recipe.cost_per_unit`) + subtotal |
| **Packaging** | Each packaging line + subtotal |
| **Energy — Electricity** | `(production_time_minutes / 60) × electricity_cost_per_hour` *(if ELECTRIC or BOTH)* |
| **Energy — Gas** | `(production_time_minutes / 60) × gas_cost_per_hour` *(if GAS or BOTH)* |
| **Labor** | `labor_hours × labor_rate.cost_per_hour` |
| **Overhead** | Applied flat or as percentage of `(ingredients + sub-recipes + packaging + energy + labor)` |
| **Total Batch Cost** | Sum of all above |
| **Cost per Unit** | `Total Batch Cost / batch_size` |
| **Suggested Retail Price** | `Cost per Unit × (1 + target_margin / 100)` |

- [ ] A `target_margin_percent` is configurable globally (default: 200%, meaning cost × 3).
- [ ] Individual recipes can override the global margin with a `margin_override_percent`.
- [ ] The breakdown can be printed or exported to PDF.
- [ ] All monetary values are shown in the configured currency (default: USD; currency symbol is configurable in Settings).

---

**US-RE-05 — Duplicate a Recipe**
> *As an Owner, I want to duplicate an existing recipe as a starting point for a variation, so that I don't have to rebuild similar recipes from scratch.*

**Acceptance Criteria:**
- [ ] A "Duplicate" action creates a new recipe with `(name) — Copy`, status `DRAFT`, and all ingredient lines, sub-recipe lines, and packaging lines copied.
- [ ] Production parameters (`production_time_minutes`, `energy_type`, `labor_hours`, `labor_rate_id`) are also copied.
- [ ] The original recipe is unaffected.
- [ ] The new recipe gets a new `recipe_id` and `created_at` timestamp.

---

**US-RE-06 — Version a Recipe**
> *As an Owner, I want to save a new version of a recipe when I make significant changes, so that I can track how a recipe's cost has evolved over time.*

**Acceptance Criteria:**
- [ ] When editing an `ACTIVE` recipe, the owner can choose "Save as New Version" — this increments the `version` field and archives the previous version.
- [ ] The cost breakdown for any prior version can be viewed (read-only).
- [ ] Only the latest `ACTIVE` version of a recipe is used in order processing *(relevant for Sprint 3)*.
- [ ] When a new version is saved, `cost_snapshot` values are locked on all ingredient, sub-recipe, and packaging lines, preserving the cost at that moment in time.

---

**US-RE-07 — Configure the Global Margin Target**
> *As an Owner, I want to set a global target margin percentage that is applied to all recipes by default, so that the system automatically suggests a retail price for every product I produce.*

**Acceptance Criteria:**
- [ ] A "Pricing Settings" screen allows entry of `default_margin_percent` (decimal, e.g., `200` = cost × 3).
- [ ] Individual recipes can override this with `margin_override_percent`.
- [ ] The SRP formula is: `Cost per Unit × (1 + margin% / 100)`.
- [ ] Currency symbol is configurable here (e.g., "$", "€", "ARS $").

---

**US-RE-08 — Search and Filter the Recipe Catalog**
> *As an Owner, I want to search and filter my list of recipes by name, category, and status, so that I can quickly find the recipe I need in a growing catalog.*

**Acceptance Criteria:**
- [ ] The recipe list shows: `name`, `category`, `batch_size`, `yield_unit`, `cost_per_unit`, `SRP`, `status`, `last updated`.
- [ ] Searchable by recipe name.
- [ ] Filterable by: `category`, `status` (`DRAFT`, `ACTIVE`, `ARCHIVED`).
- [ ] Sortable by: name, cost per unit, last updated.

---

## 5. Data Model Summary

> [!NOTE]
> This is a conceptual model. Exact column types are for PostgreSQL implementation. All monetary fields use `NUMERIC` (never `FLOAT`) to prevent rounding errors.

```
ingredients
  id (UUID PK)
  name (VARCHAR, unique CI)
  category_id (FK → ingredient_categories)
  base_unit (ENUM: GRAM, MILLILITER)
  purchase_quantity_in_base_unit (NUMERIC(12,4))   ← e.g. 1000 (for a 1 kg bag)
  purchase_price (NUMERIC(12,4))                   ← Entered manually in Sprint 1
  price_source (ENUM: API, MANUAL, default MANUAL) ← Sprint 2: set to API when fetched
  cost_per_base_unit (NUMERIC(12,6), computed)     ← purchase_price / purchase_quantity
  is_active (BOOLEAN, default TRUE)
  created_at, updated_at (TIMESTAMPTZ)

ingredient_categories
  id (UUID PK)
  name (VARCHAR, unique CI)

ingredient_price_history
  id (UUID PK)
  ingredient_id (FK → ingredients)
  old_price (NUMERIC(12,4))
  new_price (NUMERIC(12,4))
  price_source (ENUM: API, MANUAL)                 ← Sprint 2: automated alert comparison point
  changed_at (TIMESTAMPTZ)
  changed_by (VARCHAR)

packaging_items
  id (UUID PK)
  name (VARCHAR, unique CI)
  unit_cost (NUMERIC(12,4))
  unit_description (VARCHAR)
  notes (TEXT, nullable)
  is_active (BOOLEAN, default TRUE)
  created_at, updated_at (TIMESTAMPTZ)

packaging_price_history
  id (UUID PK)
  packaging_item_id (FK → packaging_items)
  old_price (NUMERIC(12,4))
  new_price (NUMERIC(12,4))
  changed_at (TIMESTAMPTZ)
  changed_by (VARCHAR)

packaging_kits
  id (UUID PK)
  name (VARCHAR, unique CI)
  is_active (BOOLEAN, default TRUE)

packaging_kit_lines
  id (UUID PK)
  kit_id (FK → packaging_kits)
  packaging_item_id (FK → packaging_items)
  quantity (NUMERIC(10,4))

energy_rates
  id (UUID PK)
  electricity_cost_per_hour (NUMERIC(10,4))        ← Direct hourly cost, entered by owner
  gas_cost_per_hour (NUMERIC(10,4))                ← Direct hourly cost, entered by owner
  recorded_at (TIMESTAMPTZ)                        ← History preserved for past recipe accuracy

labor_rates
  id (UUID PK)
  rate_name (VARCHAR)
  cost_per_hour (NUMERIC(10,4))
  is_active (BOOLEAN, default TRUE)
  created_at (TIMESTAMPTZ)

overhead_config
  id (UUID PK)
  overhead_type (ENUM: FLAT_PER_BATCH, PERCENTAGE_OF_DIRECT_COST)
  overhead_value (NUMERIC(10,4))
  recorded_at (TIMESTAMPTZ)

recipes
  id (UUID PK)
  name (VARCHAR)
  description (TEXT, nullable)
  category (VARCHAR, nullable)
  batch_size (INTEGER)
  yield_unit (VARCHAR)
  version (INTEGER, default 1)
  status (ENUM: DRAFT, ACTIVE, ARCHIVED)
  source (ENUM: MANUAL, AI_GENERATED, default MANUAL)     ← Sprint 4 ready, not user-editable
  production_time_minutes (NUMERIC(8,2), nullable)
  energy_type (ENUM: ELECTRIC, GAS, BOTH, NONE)
  labor_rate_id (FK → labor_rates, nullable)
  labor_hours (NUMERIC(8,2), nullable)
  margin_override_percent (NUMERIC(6,2), nullable)
  created_at, updated_at (TIMESTAMPTZ)

recipe_ingredient_lines
  id (UUID PK)
  recipe_id (FK → recipes)
  ingredient_id (FK → ingredients)
  quantity_in_base_unit (NUMERIC(12,4))
  cost_snapshot (NUMERIC(12,6))    ← Locked at version-save time; live drafts use current rates

recipe_sub_recipe_lines
  id (UUID PK)
  recipe_id (FK → recipes)            ← The parent (composite) recipe
  sub_recipe_id (FK → recipes)        ← The child (component) recipe; must be ACTIVE
  quantity (NUMERIC(10,4))            ← Number of units of the sub-recipe consumed
  cost_snapshot (NUMERIC(12,6))       ← sub_recipe.cost_per_unit at version-save time

recipe_packaging_lines
  id (UUID PK)
  recipe_id (FK → recipes)
  packaging_item_id (FK → packaging_items, nullable)
  packaging_kit_id (FK → packaging_kits, nullable)
  quantity (NUMERIC(10,4))
  cost_snapshot (NUMERIC(12,6))

app_settings
  key (VARCHAR PK)
  value (TEXT)
  ← Stores: default_margin_percent, currency_symbol
```

---

## 6. API Endpoint Summary (FastAPI)

> [!NOTE]
> All endpoints live under `/api/v1/`. Authentication (JWT) is out of Sprint 1 scope but the versioned prefix ensures it can be layered in Sprint 2.

| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/ingredients` | List all / Create ingredient |
| GET/PUT/DELETE | `/ingredients/{id}` | Get / Update / Soft-delete ingredient |
| GET | `/ingredients/{id}/price-history` | View price history |
| GET/POST | `/packaging-items` | List all / Create packaging item |
| GET/PUT/DELETE | `/packaging-items/{id}` | Get / Update / Soft-delete item |
| GET/POST | `/packaging-kits` | List all / Create kit |
| GET/PUT/DELETE | `/packaging-kits/{id}` | Get / Update / Soft-delete kit |
| GET/POST | `/labor-rates` | List / Create labor rate |
| GET/PUT | `/energy-rates` | Get current rates / Save new rates |
| GET/PUT | `/overhead-config` | Get / Update overhead config |
| GET/PUT | `/settings` | Get / Update app-wide settings |
| GET/POST | `/recipes` | List all / Create recipe |
| GET/PUT/DELETE | `/recipes/{id}` | Get / Update / Archive recipe |
| POST | `/recipes/{id}/duplicate` | Duplicate recipe (copies ingredient, sub-recipe, and packaging lines) |
| POST | `/recipes/{id}/new-version` | Save as new version |
| GET | `/recipes/{id}/cost-breakdown` | Fetch full itemized cost breakdown |
| GET | `/recipes/{id}/versions` | List all versions |
| GET/POST | `/recipes/{id}/sub-recipe-lines` | List / Add sub-recipe lines to a recipe |
| DELETE | `/recipes/{id}/sub-recipe-lines/{line_id}` | Remove a sub-recipe line |

---

## 7. Business Rules

| ID | Rule |
|---|---|
| BR-01 | No hard deletes are permitted on any master data entity. All deletions are soft deletes (`is_active = false` or `status = ARCHIVED`). |
| BR-02 | `cost_per_base_unit` is always derived as `purchase_price / purchase_quantity_in_base_unit`; it is never entered manually. |
| BR-03 | A recipe cannot be set to `ACTIVE` if any of its ingredient lines reference an inactive ingredient, or if any of its sub-recipe lines reference a non-`ACTIVE` recipe. |
| BR-04 | All monetary values are stored with at least 4 decimal places (`NUMERIC`) to avoid rounding errors in cost accumulation. |
| BR-05 | Energy cost uses the most recently recorded `energy_rates` row (latest `recorded_at`). |
| BR-06 | The `cost_snapshot` field on recipe ingredient lines, sub-recipe lines, and packaging lines locks the cost at the time a recipe version is saved. Live (DRAFT) recipes always use current rates. |
| BR-07 | At least one ingredient line **or** one sub-recipe line is required to activate a recipe. |
| BR-08 | The `source` field on recipes defaults to `MANUAL` and is never editable by the user. It is reserved for the Sprint 4 AI engine. |
| BR-09 | `base_unit` is limited to `GRAM` (all solids) and `MILLILITER` (all liquids). No other units are supported in Sprint 1. |
| BR-10 | A recipe may not reference itself as a sub-recipe (direct self-reference). The API must reject any `recipe_sub_recipe_lines` insert where `recipe_id = sub_recipe_id`. |
| BR-11 | `price_source` defaults to `MANUAL` for all Sprint 1 ingredient entries. The field is reserved for Sprint 2's market API integration and must not be exposed as an editable field in the Sprint 1 UI. |

---

## 8. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Performance** | The `/recipes/{id}/cost-breakdown` endpoint must respond in < 500 ms for recipes with up to 50 ingredient lines and up to 10 sub-recipe lines. |
| **Data Integrity** | All price history tables must be written atomically with every price update — no update may succeed without a history record. |
| **Extensibility** | The schema must accommodate Sprint 2 (full API price automation & alerts), Sprint 3 (inventory deductions), and Sprint 4 (AI recipe source) without destructive migrations. |
| **Auditability** | Every mutation must log `updated_at` and `updated_by` (string; nullable for Sprint 1; FK to users table in a future sprint). |
| **Portability** | All monetary calculations must use PostgreSQL `NUMERIC` types — never `FLOAT`. |
| **Usability** | The UI must be fully operable by a non-technical business owner without training documentation. |

---

## 9. Out of Scope for Sprint 1

| Feature | Target Sprint |
|---|---|
| Automated recurring price sync from market API | Sprint 2 |
| Price increase alerts & notifications | Sprint 2 |
| User authentication & role-based access control | Sprint 2 (recommended) |
| Order creation and inventory deduction | Sprint 3 |
| Stock level tracking per ingredient | Sprint 3 |
| AI Chat for recipe dictation | Sprint 4 |
| Mobile-optimized responsive UI | Post-Sprint 1 polish |
| PDF/Excel report generation | Post-Sprint 1 polish |

---

## 10. Definition of Done — Sprint 1

A Sprint 1 story is considered **Done** when:

- [ ] The database migration for all required tables is written and runs cleanly.
- [ ] The FastAPI endpoint(s) for the story are implemented and return correct responses.
- [ ] Input validation (Pydantic models) rejects invalid payloads with meaningful error messages.
- [ ] The cost calculation logic is unit-tested with at least 3 test cases per calculation rule.
- [ ] The UI form/view for the story is functional and connected to the API.
- [ ] The story's acceptance criteria are demonstrably met in a walkthrough.

---

*Document Version: 3.0 | Author: Business Analyst (AI-assisted) | Revised: 2026-05-28*
