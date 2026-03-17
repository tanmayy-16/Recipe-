#!/usr/bin/env python3
"""
Dishcraft Recipe Finder — Python backend with SQLite
Run: python server.py
Then open: http://localhost:8080
"""

import sqlite3, json, os, re
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

DB_PATH = os.path.join(os.path.dirname(__file__), "recipes.db")

# ─── Database setup ──────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS recipes (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT,
            category    TEXT    DEFAULT 'Other',
            cuisine     TEXT    DEFAULT 'International',
            prep_time   INTEGER DEFAULT 0,
            cook_time   INTEGER DEFAULT 0,
            servings    INTEGER DEFAULT 2,
            difficulty  TEXT    DEFAULT 'Medium',
            emoji       TEXT    DEFAULT '🍽️',
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS ingredients (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL,
            name      TEXT    NOT NULL,
            quantity  TEXT,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS steps (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL,
            step_no   INTEGER NOT NULL,
            instruction TEXT NOT NULL,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
        );
    """)
    conn.commit()

    # Seed data if empty
    if c.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
        seed_recipes(conn)
    conn.close()

def seed_recipes(conn):
    c = conn.cursor()
    recipes = [
        {
            "title": "Classic Spaghetti Carbonara",
            "description": "A rich, creamy Roman pasta dish made without cream — just eggs, pecorino, guanciale, and black pepper.",
            "category": "Main Course", "cuisine": "Italian",
            "prep_time": 10, "cook_time": 20, "servings": 4,
            "difficulty": "Medium", "emoji": "🍝",
            "ingredients": [
                ("spaghetti","400g"), ("guanciale or pancetta","200g"),
                ("eggs","4 large"), ("pecorino romano","100g"),
                ("black pepper","2 tsp"), ("salt","to taste")
            ],
            "steps": [
                "Boil salted water and cook spaghetti until al dente.",
                "Fry guanciale in a dry pan over medium heat until crispy. Remove from heat.",
                "Whisk eggs with grated pecorino and plenty of black pepper.",
                "Drain pasta, reserving 1 cup of pasta water.",
                "Off heat, toss pasta with guanciale, then slowly mix in egg mixture, adding pasta water to loosen.",
                "Serve immediately with extra pecorino and black pepper."
            ]
        },
        {
            "title": "Chicken Tikka Masala",
            "description": "Tender marinated chicken in a velvety spiced tomato cream sauce. A beloved classic.",
            "category": "Main Course", "cuisine": "Indian",
            "prep_time": 30, "cook_time": 40, "servings": 4,
            "difficulty": "Medium", "emoji": "🍛",
            "ingredients": [
                ("chicken breast","700g"), ("yogurt","200ml"),
                ("tomatoes","400g can"), ("onion","2 large"),
                ("garlic","4 cloves"), ("ginger","2 inch piece"),
                ("heavy cream","200ml"), ("garam masala","2 tsp"),
                ("cumin","1 tsp"), ("turmeric","1 tsp"),
                ("chili powder","1 tsp"), ("butter","2 tbsp")
            ],
            "steps": [
                "Marinate chicken with yogurt, garlic, ginger, and spices for at least 1 hour.",
                "Grill or pan-fry chicken until charred and cooked through. Set aside.",
                "Sauté onions in butter until golden. Add garlic and ginger paste.",
                "Add canned tomatoes and remaining spices. Simmer 15 minutes.",
                "Blend sauce until smooth. Return to pan and add cream.",
                "Add grilled chicken, simmer 10 minutes. Garnish with cilantro."
            ]
        },
        {
            "title": "Avocado Toast with Poached Eggs",
            "description": "Creamy smashed avocado on crispy sourdough, topped with perfectly poached eggs and chili flakes.",
            "category": "Breakfast", "cuisine": "International",
            "prep_time": 10, "cook_time": 10, "servings": 2,
            "difficulty": "Easy", "emoji": "🥑",
            "ingredients": [
                ("sourdough bread","4 slices"), ("avocados","2 ripe"),
                ("eggs","4"), ("lemon juice","1 tbsp"),
                ("red chili flakes","1 tsp"), ("salt","to taste"),
                ("black pepper","to taste"), ("vinegar","1 tsp")
            ],
            "steps": [
                "Toast sourdough slices until golden and crispy.",
                "Mash avocado with lemon juice, salt, and pepper.",
                "Bring a pot of water with vinegar to a gentle simmer.",
                "Crack each egg into a cup and slide into simmering water. Poach 3 minutes.",
                "Spread avocado on toast, top with poached eggs.",
                "Season with chili flakes, salt, and pepper. Serve immediately."
            ]
        },
        {
            "title": "Vegetable Stir Fry",
            "description": "A colourful, crunchy stir fry with seasonal vegetables in a savory ginger-soy sauce.",
            "category": "Main Course", "cuisine": "Asian",
            "prep_time": 15, "cook_time": 10, "servings": 3,
            "difficulty": "Easy", "emoji": "🥦",
            "ingredients": [
                ("broccoli","1 head"), ("bell peppers","2"),
                ("carrots","2"), ("snap peas","100g"),
                ("garlic","3 cloves"), ("ginger","1 inch piece"),
                ("soy sauce","3 tbsp"), ("sesame oil","1 tbsp"),
                ("vegetable oil","2 tbsp"), ("cornstarch","1 tsp")
            ],
            "steps": [
                "Chop all vegetables into bite-sized pieces.",
                "Mix soy sauce, sesame oil, and cornstarch for the sauce.",
                "Heat oil in a wok over high heat until smoking.",
                "Add garlic and ginger, stir fry 30 seconds.",
                "Add carrots and broccoli, stir fry 3 minutes.",
                "Add remaining vegetables and sauce. Toss 2 minutes. Serve over rice."
            ]
        },
        {
            "title": "Chocolate Lava Cake",
            "description": "Decadent individual chocolate cakes with a molten, gooey center. Pure indulgence.",
            "category": "Dessert", "cuisine": "French",
            "prep_time": 15, "cook_time": 12, "servings": 4,
            "difficulty": "Medium", "emoji": "🍫",
            "ingredients": [
                ("dark chocolate","200g"), ("butter","150g"),
                ("eggs","4 large"), ("egg yolks","2"),
                ("sugar","80g"), ("flour","40g"),
                ("cocoa powder","for dusting"), ("vanilla extract","1 tsp")
            ],
            "steps": [
                "Preheat oven to 200°C. Grease 4 ramekins and dust with cocoa.",
                "Melt chocolate and butter together. Cool slightly.",
                "Whisk eggs, yolks, and sugar until thick and pale.",
                "Fold chocolate mixture into eggs, then fold in flour.",
                "Pour into ramekins. Refrigerate 30 minutes (or bake immediately).",
                "Bake 10–12 minutes until edges set but center jiggles. Serve immediately."
            ]
        },
        {
            "title": "Greek Salad",
            "description": "A refreshing classic with ripe tomatoes, cucumbers, olives, and feta drizzled in olive oil.",
            "category": "Salad", "cuisine": "Greek",
            "prep_time": 15, "cook_time": 0, "servings": 4,
            "difficulty": "Easy", "emoji": "🥗",
            "ingredients": [
                ("tomatoes","4 large"), ("cucumber","1"),
                ("red onion","1/2"), ("kalamata olives","100g"),
                ("feta cheese","200g"), ("olive oil","4 tbsp"),
                ("dried oregano","1 tsp"), ("salt","to taste"),
                ("lemon juice","1 tbsp")
            ],
            "steps": [
                "Chop tomatoes into wedges, cucumber into chunks.",
                "Slice red onion into thin rings.",
                "Combine vegetables and olives in a large bowl.",
                "Top with a block of feta cheese.",
                "Drizzle generously with olive oil and lemon juice.",
                "Sprinkle with oregano and salt. Serve immediately."
            ]
        },
        {
            "title": "Butter Chicken (Murgh Makhani)",
            "description": "Creamy, mildly spiced tomato sauce with tender chicken. The most loved Indian dish worldwide.",
            "category": "Main Course", "cuisine": "Indian",
            "prep_time": 20, "cook_time": 35, "servings": 4,
            "difficulty": "Medium", "emoji": "🍗",
            "ingredients": [
                ("chicken","700g"), ("butter","3 tbsp"),
                ("onion","1 large"), ("tomatoes","500g"),
                ("garlic","4 cloves"), ("ginger","1 inch"),
                ("cream","150ml"), ("kashmiri chili","2 tsp"),
                ("garam masala","1.5 tsp"), ("sugar","1 tsp"),
                ("fenugreek leaves","1 tsp")
            ],
            "steps": [
                "Marinate chicken in spices and yogurt. Cook in oven or pan until done.",
                "Sauté onions in butter until golden. Add garlic and ginger.",
                "Add tomatoes, chili powder, and cook until soft.",
                "Blend the sauce until very smooth. Strain for extra silkiness.",
                "Simmer sauce, add butter, cream, sugar, and fenugreek.",
                "Add cooked chicken, simmer 10 minutes. Serve with naan."
            ]
        },
        {
            "title": "Banana Pancakes",
            "description": "Fluffy, naturally sweet pancakes made with ripe bananas. Quick weekend breakfast perfection.",
            "category": "Breakfast", "cuisine": "American",
            "prep_time": 10, "cook_time": 15, "servings": 2,
            "difficulty": "Easy", "emoji": "🥞",
            "ingredients": [
                ("ripe bananas","2 large"), ("eggs","2"),
                ("flour","120g"), ("milk","150ml"),
                ("baking powder","1 tsp"), ("sugar","2 tbsp"),
                ("butter","for cooking",""), ("maple syrup","to serve")
            ],
            "steps": [
                "Mash bananas until smooth in a large bowl.",
                "Add eggs, milk, and mix well.",
                "Fold in flour, baking powder, and sugar. Don't overmix.",
                "Heat butter in a non-stick pan over medium heat.",
                "Pour ladles of batter and cook until bubbles form, then flip.",
                "Serve stacked with maple syrup and fresh banana slices."
            ]
        }
    ]

    for r in recipes:
        c.execute("""INSERT INTO recipes (title,description,category,cuisine,prep_time,cook_time,servings,difficulty,emoji)
                     VALUES (?,?,?,?,?,?,?,?,?)""",
                  (r["title"],r["description"],r["category"],r["cuisine"],
                   r["prep_time"],r["cook_time"],r["servings"],r["difficulty"],r["emoji"]))
        rid = c.lastrowid
        for ing in r["ingredients"]:
            name = ing[0]; qty = ing[1] if len(ing) > 1 else ""
            c.execute("INSERT INTO ingredients (recipe_id,name,quantity) VALUES (?,?,?)", (rid,name,qty))
        for i, step in enumerate(r["steps"], 1):
            c.execute("INSERT INTO steps (recipe_id,step_no,instruction) VALUES (?,?,?)", (rid,i,step))
    conn.commit()

# ─── API Helpers ─────────────────────────────────────────────────────────────

def fetch_recipe(conn, rid):
    r = conn.execute("SELECT * FROM recipes WHERE id=?", (rid,)).fetchone()
    if not r: return None
    ings  = conn.execute("SELECT name,quantity FROM ingredients WHERE recipe_id=? ORDER BY id", (rid,)).fetchall()
    steps = conn.execute("SELECT instruction FROM steps WHERE recipe_id=? ORDER BY step_no", (rid,)).fetchall()
    return {**dict(r), "ingredients": [dict(i) for i in ings], "steps": [s["instruction"] for s in steps]}

def search_recipes(conn, query="", ingredients=None, category="", cuisine=""):
    sql = """SELECT DISTINCT r.* FROM recipes r
             LEFT JOIN ingredients i ON i.recipe_id = r.id
             WHERE 1=1"""
    params = []

    if query:
        sql += " AND (r.title LIKE ? OR r.description LIKE ? OR r.cuisine LIKE ?)"
        q = f"%{query}%"
        params += [q, q, q]

    if category and category != "All":
        sql += " AND r.category = ?"
        params.append(category)

    if cuisine and cuisine != "All":
        sql += " AND r.cuisine = ?"
        params.append(cuisine)

    sql += " ORDER BY r.created_at DESC"
    rows = conn.execute(sql, params).fetchall()
    results = []

    for row in rows:
        recipe = dict(row)
        ings = conn.execute("SELECT name,quantity FROM ingredients WHERE recipe_id=? ORDER BY id", (row["id"],)).fetchall()
        recipe["ingredients"] = [dict(i) for i in ings]
        recipe["steps"] = []

        # Ingredient match scoring
        if ingredients:
            ing_names = [i["name"].lower() for i in ings]
            matched = [ing for ing in ingredients if any(ing.lower() in n or n in ing.lower() for n in ing_names)]
            recipe["matched_count"] = len(matched)
            recipe["matched_ingredients"] = matched
            recipe["total_ingredients"] = len(ings)
        else:
            recipe["matched_count"] = 0
            recipe["matched_ingredients"] = []
            recipe["total_ingredients"] = len(ings)

        results.append(recipe)

    # Sort by ingredient match if ingredients provided
    if ingredients:
        results.sort(key=lambda x: x["matched_count"], reverse=True)

    return results

# ─── HTTP Handler ─────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # Suppress default logs

    def send_json(self, data, status=200):
        body = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, mime):
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path   = parsed.path
        qs     = parse_qs(parsed.query)

        # Serve frontend
        if path in ("/", "/index.html"):
            self.send_file(os.path.join(os.path.dirname(__file__), "static", "index.html"), "text/html")
            return

        conn = get_db()
        try:
            # GET /api/recipes — search/list
            if path == "/api/recipes":
                query      = qs.get("q", [""])[0]
                ings_raw   = qs.get("ingredients", [""])[0]
                category   = qs.get("category", [""])[0]
                cuisine    = qs.get("cuisine", [""])[0]
                ingredients = [i.strip() for i in ings_raw.split(",") if i.strip()] if ings_raw else []
                results = search_recipes(conn, query, ingredients, category, cuisine)
                self.send_json({"recipes": results, "count": len(results)})

            # GET /api/recipes/<id>
            elif re.match(r"^/api/recipes/(\d+)$", path):
                rid = int(re.match(r"^/api/recipes/(\d+)$", path).group(1))
                recipe = fetch_recipe(conn, rid)
                if recipe:
                    self.send_json(recipe)
                else:
                    self.send_json({"error": "Not found"}, 404)

            # GET /api/categories
            elif path == "/api/categories":
                cats = conn.execute("SELECT DISTINCT category FROM recipes ORDER BY category").fetchall()
                self.send_json({"categories": [r["category"] for r in cats]})

            # GET /api/cuisines
            elif path == "/api/cuisines":
                cuis = conn.execute("SELECT DISTINCT cuisine FROM recipes ORDER BY cuisine").fetchall()
                self.send_json({"cuisines": [r["cuisine"] for r in cuis]})

            # GET /api/stats
            elif path == "/api/stats":
                total   = conn.execute("SELECT COUNT(*) as c FROM recipes").fetchone()["c"]
                cats    = conn.execute("SELECT COUNT(DISTINCT category) as c FROM recipes").fetchone()["c"]
                ings    = conn.execute("SELECT COUNT(*) as c FROM ingredients").fetchone()["c"]
                self.send_json({"total_recipes": total, "categories": cats, "ingredients": ings})

            else:
                self.send_json({"error": "Not found"}, 404)

        finally:
            conn.close()

    def do_POST(self):
        parsed = urlparse(self.path)
        path   = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        body   = json.loads(self.rfile.read(length)) if length else {}

        conn = get_db()
        try:
            if path == "/api/recipes":
                # Validate
                if not body.get("title"):
                    self.send_json({"error": "Title is required"}, 400); return

                c = conn.cursor()
                c.execute("""INSERT INTO recipes (title,description,category,cuisine,prep_time,cook_time,servings,difficulty,emoji)
                             VALUES (?,?,?,?,?,?,?,?,?)""",
                          (body.get("title",""), body.get("description",""),
                           body.get("category","Other"), body.get("cuisine","International"),
                           int(body.get("prep_time",0)), int(body.get("cook_time",0)),
                           int(body.get("servings",2)), body.get("difficulty","Medium"),
                           body.get("emoji","🍽️")))
                rid = c.lastrowid

                for ing in body.get("ingredients", []):
                    if ing.get("name"):
                        c.execute("INSERT INTO ingredients (recipe_id,name,quantity) VALUES (?,?,?)",
                                  (rid, ing["name"], ing.get("quantity","")))

                for i, step in enumerate(body.get("steps", []), 1):
                    if step.strip():
                        c.execute("INSERT INTO steps (recipe_id,step_no,instruction) VALUES (?,?,?)",
                                  (rid, i, step))
                conn.commit()
                self.send_json({"success": True, "id": rid, "message": "Recipe added!"})

            else:
                self.send_json({"error": "Not found"}, 404)

        except Exception as e:
            self.send_json({"error": str(e)}, 500)
        finally:
            conn.close()

    def do_DELETE(self):
        match = re.match(r"^/api/recipes/(\d+)$", self.path)
        if match:
            rid = int(match.group(1))
            conn = get_db()
            try:
                conn.execute("DELETE FROM steps WHERE recipe_id=?", (rid,))
                conn.execute("DELETE FROM ingredients WHERE recipe_id=?", (rid,))
                conn.execute("DELETE FROM recipes WHERE id=?", (rid,))
                conn.commit()
                self.send_json({"success": True, "message": "Recipe deleted"})
            finally:
                conn.close()
        else:
            self.send_json({"error": "Not found"}, 404)


# ─── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    PORT = 8080
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    print(f"\n🍽️  Dishcraft is running!")
    print(f"   Open → http://localhost:{PORT}\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n   Server stopped.")
