from datetime import datetime

import aiosqlite

from config import ADMINS, DB_PATH, DEFAULT_SETTINGS

_conn: aiosqlite.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id      INTEGER NOT NULL UNIQUE,
    username   TEXT,
    full_name  TEXT,
    is_admin   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS categories (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    title   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    price       REAL    NOT NULL DEFAULT 0,
    content     TEXT    NOT NULL DEFAULT '',
    ptype       TEXT    NOT NULL DEFAULT 'single',
    stock       INTEGER NOT NULL DEFAULT 1,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id),
    product_id     INTEGER,
    game_title     TEXT    NOT NULL DEFAULT '',
    category_title TEXT    NOT NULL DEFAULT '',
    product_title  TEXT    NOT NULL,
    price          REAL    NOT NULL DEFAULT 0,
    method         TEXT    NOT NULL DEFAULT '',
    status         TEXT    NOT NULL DEFAULT 'new',
    content        TEXT    NOT NULL DEFAULT '',
    platega_id     TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL,
    closed_at      TEXT
);

CREATE TABLE IF NOT EXISTS product_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    content    TEXT    NOT NULL,
    order_id   INTEGER,
    sold_at    TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_cat_game    ON categories(game_id);
CREATE INDEX IF NOT EXISTS idx_prod_cat    ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_order_user  ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_order_state ON orders(status);
CREATE INDEX IF NOT EXISTS idx_items_prod  ON product_items(product_id);
"""

MIGRATIONS = [
    ("orders", "platega_id", "ALTER TABLE orders ADD COLUMN platega_id TEXT NOT NULL DEFAULT ''"),
]


TYPE_NAMES = {
    "single": "Одноразовый",
    "multi": "Многоразовый",
    "infinite": "Бесконечный",
}

METHOD_NAMES = {
    "card": "💳 Карта (p2p)",
    "sbp": "⚡️ СБП (p2p)",
    "crypto": "🪙 Криптовалюта (p2p)",
    "api": "💳 Онлайн-оплата",
    "api0": "💳 Онлайн-оплата",
    "api2": "⚡️ СБП (онлайн)",
    "api11": "💳 Банковская карта (онлайн)",
    "api12": "🌍 Зарубежная карта (онлайн)",
    "api13": "🪙 Криптовалюта (онлайн)",
}


def method_name(code: str) -> str:
    return METHOD_NAMES.get(code or "", code or "—")


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


async def init() -> None:
    global _conn
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    _conn = await aiosqlite.connect(DB_PATH)
    _conn.row_factory = aiosqlite.Row
    await _conn.execute("PRAGMA foreign_keys = ON")
    await _conn.executescript(SCHEMA)
    await _migrate()
    for key, value in DEFAULT_SETTINGS.items():
        await _conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
        )
    await _conn.commit()


async def _migrate() -> None:
    for table, column, statement in MIGRATIONS:
        async with _conn.execute(f"PRAGMA table_info({table})") as cur:
            columns = {row[1] for row in await cur.fetchall()}
        if column not in columns:
            await _conn.execute(statement)

    async with _conn.execute(
        """
        SELECT p.id, p.stock, p.content FROM products p
        WHERE p.ptype = 'multi' AND p.stock > 0
          AND NOT EXISTS (SELECT 1 FROM product_items i WHERE i.product_id = p.id)
        """
    ) as cur:
        legacy = await cur.fetchall()
    for row in legacy:
        for _ in range(row[1]):
            await _conn.execute(
                "INSERT INTO product_items (product_id, content) VALUES (?, ?)",
                (row[0], row[2]),
            )

    await _conn.commit()


async def close() -> None:
    if _conn is not None:
        await _conn.close()


def _db() -> aiosqlite.Connection:
    if _conn is None:
        raise RuntimeError("База не инициализирована: вызовите db.init()")
    return _conn


async def _fetchall(sql: str, params: tuple = ()) -> list[aiosqlite.Row]:
    async with _db().execute(sql, params) as cur:
        return await cur.fetchall()


async def _fetchone(sql: str, params: tuple = ()) -> aiosqlite.Row | None:
    async with _db().execute(sql, params) as cur:
        return await cur.fetchone()


async def _execute(sql: str, params: tuple = ()) -> int:
    cur = await _db().execute(sql, params)
    await _db().commit()
    return cur.lastrowid


async def upsert_user(tg_id: int, username: str | None, full_name: str) -> None:
    await _execute(
        """
        INSERT INTO users (tg_id, username, full_name, created_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(tg_id) DO UPDATE SET username  = excluded.username,
                                         full_name = excluded.full_name
        """,
        (tg_id, username, full_name, now()),
    )


async def get_user(tg_id: int) -> aiosqlite.Row | None:
    return await _fetchone("SELECT * FROM users WHERE tg_id = ?", (tg_id,))


async def set_admin(tg_id: int, value: bool = True) -> None:
    await _execute("UPDATE users SET is_admin = ? WHERE tg_id = ?", (int(value), tg_id))


async def is_admin(tg_id: int) -> bool:
    row = await _fetchone("SELECT is_admin FROM users WHERE tg_id = ?", (tg_id,))
    return bool(row and row["is_admin"])


async def has_admin_rights(tg_id: int) -> bool:
    return tg_id in ADMINS or await is_admin(tg_id)


async def admin_ids() -> list[int]:
    rows = await _fetchall("SELECT tg_id FROM users WHERE is_admin = 1")
    return [r["tg_id"] for r in rows]


async def all_users(search: str | None = None) -> list[aiosqlite.Row]:
    if search:
        return await _fetchall(
            "SELECT * FROM users WHERE username LIKE ? ORDER BY id",
            (f"%{search.lstrip('@')}%",),
        )
    return await _fetchall("SELECT * FROM users ORDER BY id")


async def buyers(search: str | None = None) -> list[aiosqlite.Row]:
    sql = """
        SELECT u.*, COUNT(o.id) AS purchases, COALESCE(SUM(o.price), 0) AS spent
        FROM users u
        JOIN orders o ON o.user_id = u.id AND o.status = 'confirmed'
        {where}
        GROUP BY u.id
        ORDER BY spent DESC
    """
    if search:
        return await _fetchall(
            sql.format(where="WHERE u.username LIKE ?"), (f"%{search.lstrip('@')}%",)
        )
    return await _fetchall(sql.format(where=""))


async def count_users() -> int:
    row = await _fetchone("SELECT COUNT(*) AS c FROM users")
    return row["c"] if row else 0


async def get_games() -> list[aiosqlite.Row]:
    return await _fetchall("SELECT * FROM games ORDER BY title")


async def get_game(game_id: int) -> aiosqlite.Row | None:
    return await _fetchone("SELECT * FROM games WHERE id = ?", (game_id,))


async def add_game(title: str) -> int:
    return await _execute("INSERT INTO games (title) VALUES (?)", (title,))


async def del_game(game_id: int) -> None:
    await _execute("DELETE FROM games WHERE id = ?", (game_id,))


async def get_categories(game_id: int) -> list[aiosqlite.Row]:
    return await _fetchall(
        "SELECT * FROM categories WHERE game_id = ? ORDER BY title", (game_id,)
    )


async def get_category(cat_id: int) -> aiosqlite.Row | None:
    return await _fetchone(
        """
        SELECT c.*, g.title AS game_title
        FROM categories c JOIN games g ON g.id = c.game_id
        WHERE c.id = ?
        """,
        (cat_id,),
    )


async def add_category(game_id: int, title: str) -> int:
    return await _execute(
        "INSERT INTO categories (game_id, title) VALUES (?, ?)", (game_id, title)
    )


async def del_category(cat_id: int) -> None:
    await _execute("DELETE FROM categories WHERE id = ?", (cat_id,))


async def get_products(cat_id: int, only_active: bool = False) -> list[aiosqlite.Row]:
    sql = "SELECT * FROM products WHERE category_id = ?"
    if only_active:
        sql += " AND is_active = 1 AND (stock > 0 OR stock = -1)"
    sql += " ORDER BY price"
    return await _fetchall(sql, (cat_id,))


async def get_product(product_id: int) -> aiosqlite.Row | None:
    return await _fetchone(
        """
        SELECT p.*, c.title AS category_title, c.game_id, g.title AS game_title
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN games g      ON g.id = c.game_id
        WHERE p.id = ?
        """,
        (product_id,),
    )


async def add_product(
    cat_id: int, title: str, description: str, price: float,
    ptype: str, stock: int, content: str, items: list[str] | None = None,
) -> int:
    if ptype == "multi":
        items = items or [content] * stock
        stock = len(items)
        content = ""

    product_id = await _execute(
        """
        INSERT INTO products
            (category_id, title, description, price, content, ptype, stock, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (cat_id, title, description, price, content, ptype, stock, now()),
    )

    if ptype == "multi":
        for item in items:
            await _execute(
                "INSERT INTO product_items (product_id, content) VALUES (?, ?)",
                (product_id, item),
            )
    return product_id


async def get_items(product_id: int, only_available: bool = True) -> list[aiosqlite.Row]:
    sql = "SELECT * FROM product_items WHERE product_id = ?"
    if only_available:
        sql += " AND order_id IS NULL"
    return await _fetchall(sql + " ORDER BY id", (product_id,))


async def sold_count(product_id: int) -> int:
    row = await _fetchone(
        "SELECT COUNT(*) AS c FROM product_items WHERE product_id = ? AND order_id IS NOT NULL",
        (product_id,),
    )
    return row["c"] if row else 0


async def _sync_stock(product_id: int) -> int:
    left = len(await get_items(product_id))
    await _execute(
        "UPDATE products SET stock = ?, is_active = ? WHERE id = ?",
        (left, int(left > 0), product_id),
    )
    return left


async def add_items(product_id: int, items: list[str]) -> int:
    for item in items:
        await _execute(
            "INSERT INTO product_items (product_id, content) VALUES (?, ?)",
            (product_id, item),
        )
    return await _sync_stock(product_id)


async def update_product(product_id: int, field: str, value) -> None:
    if field not in {"title", "description", "price", "content", "stock", "ptype"}:
        raise ValueError(f"Недопустимое поле товара: {field}")
    await _execute(f"UPDATE products SET {field} = ? WHERE id = ?", (value, product_id))


async def set_stock(product_id: int, value: int) -> None:
    product = await get_product(product_id)
    if product is None:
        return

    if value == -1:
        ptype = "infinite"
    elif value == 1:
        ptype = "single"
    else:
        ptype = "multi"

    await _execute(
        "UPDATE products SET stock = ?, ptype = ?, is_active = ? WHERE id = ?",
        (value, ptype, int(value != 0), product_id),
    )

    if ptype != "multi":
        return

    if product["content"]:
        await _execute(
            "DELETE FROM product_items WHERE product_id = ? AND order_id IS NULL",
            (product_id,),
        )
        await add_items(product_id, [product["content"]] * value)
    else:
        await _sync_stock(product_id)


async def toggle_product(product_id: int) -> None:
    await _execute(
        "UPDATE products SET is_active = 1 - is_active WHERE id = ?", (product_id,)
    )


async def del_product(product_id: int) -> None:
    await _execute("DELETE FROM products WHERE id = ?", (product_id,))


async def take_unit(product_id: int, order_id: int) -> str | None:
    product = await get_product(product_id)
    if product is None:
        return None

    if product["ptype"] == "infinite":
        return product["content"]

    if product["ptype"] == "single":
        if product["stock"] <= 0:
            return None
        await _execute("DELETE FROM products WHERE id = ?", (product_id,))
        return product["content"]

    item = await _fetchone(
        "SELECT id, content FROM product_items "
        "WHERE product_id = ? AND order_id IS NULL ORDER BY id LIMIT 1",
        (product_id,),
    )
    if item is None:
        return None

    await _execute(
        "UPDATE product_items SET order_id = ?, sold_at = ? WHERE id = ?",
        (order_id, now(), item["id"]),
    )
    await _sync_stock(product_id)
    return item["content"]


async def create_order(user_row_id: int, product: aiosqlite.Row) -> int:
    return await _execute(
        """
        INSERT INTO orders
            (user_id, product_id, game_title, category_title,
             product_title, price, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'new', ?)
        """,
        (
            user_row_id, product["id"], product["game_title"],
            product["category_title"], product["title"], product["price"], now(),
        ),
    )


async def get_order(order_id: int) -> aiosqlite.Row | None:
    return await _fetchone(
        """
        SELECT o.*, u.tg_id, u.username, u.full_name
        FROM orders o JOIN users u ON u.id = o.user_id
        WHERE o.id = ?
        """,
        (order_id,),
    )


async def set_order_method(order_id: int, method: str) -> None:
    await _execute(
        "UPDATE orders SET method = ?, status = 'awaiting' WHERE id = ?",
        (method, order_id),
    )


async def set_order_status(order_id: int, status: str, content: str = "") -> None:
    closed = now() if status in {"confirmed", "rejected", "canceled"} else None
    if content:
        await _execute(
            "UPDATE orders SET status = ?, content = ?, closed_at = ? WHERE id = ?",
            (status, content, closed, order_id),
        )
    else:
        await _execute(
            "UPDATE orders SET status = ?, closed_at = ? WHERE id = ?",
            (status, closed, order_id),
        )


async def user_orders(tg_id: int, status: str = "confirmed") -> list[aiosqlite.Row]:
    return await _fetchall(
        """
        SELECT o.* FROM orders o
        JOIN users u ON u.id = o.user_id
        WHERE u.tg_id = ? AND o.status = ?
        ORDER BY o.id DESC
        """,
        (tg_id, status),
    )


async def user_stats(tg_id: int) -> dict:
    row = await _fetchone(
        """
        SELECT
            COUNT(*)                                                AS total,
            SUM(CASE WHEN o.status = 'confirmed' THEN 1 ELSE 0 END) AS confirmed,
            SUM(CASE WHEN o.status = 'pending'   THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN o.status = 'rejected'  THEN 1 ELSE 0 END) AS rejected,
            COALESCE(SUM(CASE WHEN o.status = 'confirmed' THEN o.price END), 0) AS spent
        FROM orders o JOIN users u ON u.id = o.user_id
        WHERE u.tg_id = ?
        """,
        (tg_id,),
    )
    return {
        "total": row["total"] or 0,
        "confirmed": row["confirmed"] or 0,
        "pending": row["pending"] or 0,
        "rejected": row["rejected"] or 0,
        "spent": row["spent"] or 0,
    }


async def sales_stats() -> dict:
    totals = await _fetchone(
        """
        SELECT
            SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END) AS confirmed,
            SUM(CASE WHEN status = 'pending'   THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status = 'rejected'  THEN 1 ELSE 0 END) AS rejected,
            COALESCE(SUM(CASE WHEN status = 'confirmed' THEN price END), 0) AS revenue
        FROM orders
        """
    )
    by_method = await _fetchall(
        """
        SELECT method, COUNT(*) AS cnt, COALESCE(SUM(price), 0) AS sum
        FROM orders WHERE status = 'confirmed'
        GROUP BY method ORDER BY sum DESC
        """
    )
    top = await _fetchall(
        """
        SELECT product_title, COUNT(*) AS cnt, COALESCE(SUM(price), 0) AS sum
        FROM orders WHERE status = 'confirmed'
        GROUP BY product_title ORDER BY cnt DESC LIMIT 5
        """
    )
    last = await _fetchall(
        """
        SELECT o.*, u.username FROM orders o
        JOIN users u ON u.id = o.user_id
        WHERE o.status = 'confirmed'
        ORDER BY o.id DESC LIMIT 5
        """
    )
    return {
        "confirmed": totals["confirmed"] or 0,
        "pending": totals["pending"] or 0,
        "rejected": totals["rejected"] or 0,
        "revenue": totals["revenue"] or 0,
        "by_method": by_method,
        "top": top,
        "last": last,
    }


async def get_setting(key: str) -> str:
    row = await _fetchone("SELECT value FROM settings WHERE key = ?", (key,))
    return row["value"] if row else ""


async def set_setting(key: str, value: str) -> None:
    await _execute(
        """
        INSERT INTO settings (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


async def append_setting(key: str, value: str) -> None:
    current = await get_setting(key)
    await set_setting(key, f"{current}\n{value}".strip() if current else value)


async def platega_methods() -> list[str]:
    raw = (await get_setting("platega_methods")).strip()
    if not raw:
        raw = (await get_setting("platega_method")).strip()
    codes = [c.strip() for c in raw.split(",") if c.strip()]
    return codes or ["0"]


async def payment_methods() -> list[str]:
    available = []
    for method, key in (("card", "pay_card"), ("sbp", "pay_sbp"),
                        ("crypto", "pay_crypto")):
        if (await get_setting(key)).strip():
            available.append(method)
    if await platega_ready():
        available += [f"api{code}" for code in await platega_methods()]
    return available


async def platega_ready() -> bool:
    if await get_setting("platega_enabled") != "1":
        return False
    merchant = (await get_setting("platega_merchant")).strip()
    secret = (await get_setting("platega_secret")).strip()
    return bool(merchant and secret)


async def set_order_platega(order_id: int, transaction_id: str, method: str = "api") -> None:
    await _execute(
        "UPDATE orders SET platega_id = ?, method = ?, status = 'awaiting' WHERE id = ?",
        (transaction_id, method, order_id),
    )


async def get_order_by_platega(transaction_id: str) -> aiosqlite.Row | None:
    return await _fetchone(
        """
        SELECT o.*, u.tg_id, u.username, u.full_name
        FROM orders o JOIN users u ON u.id = o.user_id
        WHERE o.platega_id = ?
        """,
        (transaction_id,),
    )
