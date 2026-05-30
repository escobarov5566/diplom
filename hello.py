import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import psycopg2
from PIL import Image, ImageTk

# ==============================================================================
# ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ (Для контроля окон и роли)
# ==============================================================================
current_user_role = "гость"  # Сюда запишем роль после входа
edit_window = None  # Хранит ссылку на окно редактирования, чтобы оно было ОДНО

# Элементы интерфейса каталога (нужны глобально для функций фильтрации)
search_entry = None
supplier_combo = None
sort_combo = None
lbl_count = None
scrollable_frame = None


# ==============================================================================
# БЛОК 1. ПОДКЛЮЧЕНИЕ К БАЗЕ ДАННЫХ
# ==============================================================================
def get_connect():
    return psycopg2.connect(
        database="demo",  # Имя твоей базы
        user="postgres",  # Твой пользователь
        password="1234",  # Твой пароль
        host="localhost",
        port="5432"
    )


# ==============================================================================
# БЛОК 2. ФУНКЦИЯ ОБНОВЛЕНИЯ КАТАЛОГА (ПОИСК + СОРТИРОВКА + ФИЛЬТР)
# ==============================================================================
def update_catalog(*args):
    global search_entry, supplier_combo, sort_combo, lbl_count, scrollable_frame

    if not search_entry:
        return  # Если интерфейс еще не создался

    search_term = search_entry.get().strip().lower()
    selected_supplier = supplier_combo.get()
    selected_sort = sort_combo.get()

    query = """
        SELECT p.id, p.title, p.desc, p.price, p.amount, p.discount, 
               c.name AS category, m.name AS manufacturer, s.name AS supplier, p.image_path
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN manufacturers m ON p.manufacturer_id = m.id
        LEFT JOIN suppliers s ON p.supplier_id = s.id
        WHERE 1=1
    """
    params = []

    # Фильтр по поставщику (Сброс при "Все поставщики")
    if selected_supplier and selected_supplier != "Все поставщики":
        query += " AND s.name = %s"
        params.append(selected_supplier)

    # Поиск по ВСЕМ текстовым полям одновременно
    if search_term:
        query += """ AND (
            LOWER(p.title) LIKE %s OR 
            LOWER(p.description) LIKE %s OR 
            LOWER(c.name) LIKE %s OR 
            LOWER(m.name) LIKE %s OR 
            LOWER(s.name) LIKE %s
        )"""
        like_param = f"%{search_term}%"
        params.extend([like_param] * 5)

    # Сортировка по количеству на складе и цене
    if selected_sort == "По количеству (возр.)":
        query += " ORDER BY p.amount ASC"
    elif selected_sort == "По количеству (убыв.)":
        query += " ORDER BY p.amount DESC"
    elif selected_sort == "По цене (возр.)":
        query += " ORDER BY p.price ASC"
    elif selected_sort == "По цене (убыв.)":
        query += " ORDER BY p.price DESC"

    try:
        conn = get_connect()
        cursor = conn.cursor()
        cursor.execute(query, params)
        products = cursor.fetchall()
        cursor.close()
        conn.close()

        lbl_count.config(text=f"Найдено: {len(products)}")
        render_products(products)
    except Exception as e:
        print(f"Ошибка обновления каталога: {e}")


# ==============================================================================
# БЛОК 3. ОТРИСОВКА КАРТОЧЕК В КАТАЛОГЕ
# ==============================================================================
def render_products(products):
    global scrollable_frame, current_user_role

    # Очищаем старые карточки
    for widget in scrollable_frame.winfo_children():
        widget.destroy()

    for p in products:
        p_id, title, desc, price, amount, discount, cat, manuf, supp, img_path = p

        card = tk.Frame(scrollable_frame, borderwidth=1, relief="solid", padx=10, pady=10, width=950, height=180)
        card.pack(fill=tk.X, pady=5, padx=5)
        card.pack_propagate(False)

        # Если админ — привязываем клик по карточке для редактирования
        if current_user_role == "администратор":
            card.bind("<Button-1>", lambda event, pid=p_id: open_product_form(pid))

        # Картинка
        lbl_img = tk.Label(card)
        lbl_img.pack(side=tk.LEFT, padx=10)

        if not img_path or not os.path.exists(img_path):
            img_path = "picture.png"
        try:
            img = Image.open(img_path).resize((150, 100))
            photo = ImageTk.PhotoImage(img)
            lbl_img.config(image=photo)
            lbl_img.image = photo
            if current_user_role == "администратор":
                lbl_img.bind("<Button-1>", lambda event, pid=p_id: open_product_form(pid))
        except:
            pass

        # Текст
        info_frame = tk.Frame(card)
        info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

        tk.Label(info_frame, text=title, font=("Arial", 12, "bold"), anchor="w").pack(fill=tk.X)
        tk.Label(info_frame, text=f"Категория: {cat or '—'} | Производитель: {manuf or '—'}", font=("Arial", 9),
                 anchor="w").pack(fill=tk.X)
        tk.Label(info_frame, text=f"Поставщик: {supp or '—'}", font=("Arial", 9), anchor="w").pack(fill=tk.X)
        tk.Label(info_frame, text=desc, font=("Arial", 9, "italic"), fg="gray", anchor="w").pack(fill=tk.X)

        # Подсветка остатка
        stock_color = "red" if amount == 0 else "black"
        tk.Label(info_frame, text=f"На складе: {amount} шт.", font=("Arial", 10, "bold"), fg=stock_color,
                 anchor="w").pack(fill=tk.X)

        # Цены
        price_frame = tk.Frame(card)
        price_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=10)

        if discount > 0:
            tk.Label(price_frame, text=f"Скидка: {discount}%", font=("Arial", 10, "bold"), fg="green").pack()
            tk.Label(price_frame, text=f"{price:.2f} руб", font=("Arial", 10, "overstrike"), fg="red").pack()
            new_price = price * (1 - discount / 100)
            tk.Label(price_frame, text=f"{new_price:.2f} руб", font=("Arial", 12, "bold")).pack()
        else:
            tk.Label(price_frame, text=f"{price:.2f} руб", font=("Arial", 12, "bold")).pack(pady=15)


# ==============================================================================
# БЛОК 4. ОКНО КАТАЛОГА (Интерфейс)
# ==============================================================================
def create_catalog_window():
    global search_entry, supplier_combo, sort_combo, lbl_count, scrollable_frame, current_user_role

    window = tk.Tk()
    window.title(f"Каталог товаров — Роль: {current_user_role.upper()}")
    window.geometry("1000x650")

    top_panel = tk.Frame(window, pady=10, padx=10)
    top_panel.pack(fill=tk.X)

    tk.Label(top_panel, text="Поиск:").pack(side=tk.LEFT, padx=2)
    search_entry = tk.Entry(top_panel, width=20)
    search_entry.pack(side=tk.LEFT, padx=5)
    search_entry.bind("<KeyRelease>", update_catalog)

    tk.Label(top_panel, text="Поставщик:").pack(side=tk.LEFT, padx=2)
    supplier_combo = ttk.Combobox(top_panel, state="readonly", width=18)
    supplier_combo.pack(side=tk.LEFT, padx=5)

    # Загрузка поставщиков
    try:
        conn = get_connect()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM suppliers")
        suppliers = [r[0] for r in cursor.fetchall()]
        cursor.close()
        conn.close()
        supplier_combo['values'] = ["Все поставщики"] + suppliers
    except:
        supplier_combo['values'] = ["Все поставщики"]
    supplier_combo.current(0)
    supplier_combo.bind("<<ComboboxSelected>>", update_catalog)

    tk.Label(top_panel, text="Сортировка:").pack(side=tk.LEFT, padx=2)
    sort_combo = ttk.Combobox(top_panel, state="readonly", width=22)
    sort_combo['values'] = ["Без сортировки", "По количеству (возр.)", "По количеству (убыв.)", "По цене (возр.)",
                            "По цене (убыв.)"]
    sort_combo.current(0)
    sort_combo.pack(side=tk.LEFT, padx=5)
    sort_combo.bind("<<ComboboxSelected>>", update_catalog)

    if current_user_role == "администратор":
        btn_add = tk.Button(top_panel, text="+ Добавить товар", bg="green", fg="white", font=("Arial", 10, "bold"),
                            command=lambda: open_product_form(None))
        btn_add.pack(side=tk.LEFT, padx=15)

    lbl_count = tk.Label(top_panel, text="Найдено: 0", font=("Arial", 10, "bold"))
    lbl_count.pack(side=tk.RIGHT, padx=10)

    # Скроллбар
    container = tk.Frame(window)
    container.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    canvas = tk.Canvas(container)
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
    scrollable_frame = tk.Frame(canvas)

    scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    update_catalog()
    window.mainloop()


# ==============================================================================
# БЛОК 5. ФОРМА ДОБАВЛЕНИЯ / РЕДАКТИРОВАНИЯ (С одной копией окна)
# ==============================================================================
def open_product_form(product_id):
    global edit_window

    # ТЗ: ЗАЩИТА ОТ ОТКРЫТИЯ БОЛЕЕ ОДНОГО ОКНА
    if edit_window and edit_window.winfo_exists():
        messagebox.showwarning("Предупреждение", "Окно управления товаром уже открыто!")
        return

    edit_window = tk.Toplevel()
    edit_window.title("Добавление товара" if not product_id else "Редактирование товара")
    edit_window.geometry("480x680")
    edit_window.grab_set()  # Блокирует клики по заднему окну

    # Локальные переменные для путей фото внутри этого окна
    photo_data = {"chosen_path": "", "old_path": "", "filename": ""}

    # Вспомогательная функция для комбобоксов
    def get_ref(table):
        try:
            conn = get_connect()
            cursor = conn.cursor()
            cursor.execute(f"SELECT name FROM {table}")
            res = [r[0] for r in cursor.fetchall()]
            cursor.close()
            conn.close()
            return res
        except:
            return []

    # Поля формы
    tk.Label(edit_window, text="ID товара (Только для чтения):", font=("Arial", 9, "bold")).pack()
    ent_id = tk.Entry(edit_window, width=40)
    ent_id.pack()
    if product_id:
        ent_id.insert(0, str(product_id))
        ent_id.config(state="readonly")
    else:
        ent_id.pack_forget()

    tk.Label(edit_window, text="Наименование товара *:", font=("Arial", 9, "bold")).pack()
    ent_title = tk.Entry(edit_window, width=40)
    ent_title.pack()

    tk.Label(edit_window, text="Категория:").pack()
    cb_cat = ttk.Combobox(edit_window, state="readonly", values=get_ref("categories"), width=37)
    cb_cat.pack()

    tk.Label(edit_window, text="Описание:").pack()
    ent_desc = tk.Entry(edit_window, width=40)
    ent_desc.pack()

    tk.Label(edit_window, text="Производитель:").pack()
    cb_manuf = ttk.Combobox(edit_window, state="readonly", values=get_ref("manufacturers"), width=37)
    cb_manuf.pack()

    tk.Label(edit_window, text="Поставщик:").pack()
    cb_supp = ttk.Combobox(edit_window, state="readonly", values=get_ref("suppliers"), width=37)
    cb_supp.pack()

    tk.Label(edit_window, text="Цена (сотые доли) *:").pack()
    ent_price = tk.Entry(edit_window, width=40)
    ent_price.pack()

    tk.Label(edit_window, text="Единица измерения:").pack()
    ent_unit = tk.Entry(edit_window, width=40)
    ent_unit.pack()

    tk.Label(edit_window, text="Количество на складе *:").pack()
    ent_amount = tk.Entry(edit_window, width=40)
    ent_amount.pack()

    tk.Label(edit_window, text="Скидка (%):").pack()
    ent_discount = tk.Entry(edit_window, width=40)
    ent_discount.pack()

    lbl_form_img = tk.Label(edit_window, borderwidth=1, relief="groove")
    lbl_form_img.pack(pady=5)

    def show_form_img(path):
        if not path or not os.path.exists(path): path = "picture.png"
        try:
            img = Image.open(path).resize((300, 200))  # ОГРАНИЧЕНИЕ ПО ТЗ 300х200
            photo = ImageTk.PhotoImage(img)
            lbl_form_img.config(image=photo)
            lbl_form_img.image = photo
        except:
            pass

    def change_photo():
        fp = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg")])
        if fp:
            photo_data["chosen_path"] = fp
            photo_data["filename"] = os.path.basename(fp)
            show_form_img(fp)

    tk.Button(edit_window, text="Выбрать фото товара", command=change_photo).pack()

    # Загрузка данных, если это редактирование
    if product_id:
        conn = get_connect()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.title, c.name, p.description, m.name, s.name, p.price, p.unit, p.amount, p.discount, p.image_path
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            LEFT JOIN manufacturers m ON p.manufacturer_id = m.id
            LEFT JOIN suppliers s ON p.supplier_id = s.id
            WHERE p.id = %s
        """, (product_id,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()
        if row:
            ent_title.insert(0, str(row[0] or ''))
            cb_cat.set(row[1] or '')
            ent_desc.insert(0, str(row[2] or ''))
            cb_manuf.set(row[3] or '')
            cb_supp.set(row[4] or '')
            ent_price.insert(0, f"{row[5]:.2f}")
            ent_unit.insert(0, str(row[6] or ''))
            ent_amount.insert(0, str(row[7] or '0'))
            ent_discount.insert(0, str(row[8] or '0'))
            photo_data["old_path"] = row[9] or ''
            show_form_img(photo_data["old_path"])
    else:
        show_form_img("picture.png")

    # ФУНКЦИЯ СОХРАНЕНИЯ ВНУТРИ ОКНА
    def save_action():
        try:
            price = float(ent_price.get().replace(",", "."))
            amount = int(ent_amount.get())
            discount = float(ent_discount.get() or 0)
            if price < 0 or amount < 0: raise ValueError("Числа не могут быть отрицательными!")
            if not ent_title.get().strip(): raise ValueError("Заполните имя товара!")
        except ValueError as err:
            messagebox.showerror("Ошибка валидации", f"Проверьте поля:\n{err}")
            return

        final_path = photo_data["old_path"]
        if photo_data["chosen_path"]:
            final_path = os.path.join(os.getcwd(), photo_data["filename"])
            # Удаление старого фото по ТЗ
            if photo_data["old_path"] and os.path.exists(photo_data["old_path"]) and photo_data[
                "old_path"] != "picture.png":
                try:
                    os.remove(photo_data["old_path"])
                except:
                    pass
            # Ресайз и сохранение
            img = Image.open(photo_data["chosen_path"]).resize((300, 200))
            img.save(final_path)

        conn = get_connect()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM categories WHERE name=%s", (cb_cat.get(),))
        c_id = cursor.fetchone()
        cursor.execute("SELECT id FROM manufacturers WHERE name=%s", (cb_manuf.get(),))
        m_id = cursor.fetchone()
        cursor.execute("SELECT id FROM suppliers WHERE name=%s", (cb_supp.get(),))
        s_id = cursor.fetchone()

        c_id = c_id[0] if c_id else None
        m_id = m_id[0] if m_id else None
        s_id = s_id[0] if s_id else None

        if product_id:
            cursor.execute("""
                UPDATE products SET title=%s, category_id=%s, description=%s, manufacturer_id=%s, supplier_id=%s,
                price=%s, unit=%s, amount=%s, discount=%s, image_path=%s WHERE id=%s
            """, (ent_title.get().strip(), c_id, ent_desc.get().strip(), m_id, s_id, price, ent_unit.get().strip(),
                  amount, discount, final_path, product_id))
        else:
            cursor.execute("""
                INSERT INTO products (title, category_id, description, manufacturer_id, supplier_id, price, unit, amount, discount, image_path)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (ent_title.get().strip(), c_id, ent_desc.get().strip(), m_id, s_id, price, ent_unit.get().strip(),
                  amount, discount, final_path))

        conn.commit()
        cursor.close()
        conn.close()
        messagebox.showinfo("Успех", "Товар сохранен!")
        update_catalog()  # Обновляем список на главном экране
        edit_window.destroy()

    # ФУНКЦИЯ УДАЛЕНИЯ ВНУТРИ ОКНА
    def delete_action():
        conn = get_connect()
        cursor = conn.cursor()
        # ТЗ: Защита от удаления, если товар есть в заказах
        try:
            cursor.execute("SELECT 1 FROM order_products WHERE product_id = %s", (product_id,))
            in_order = cursor.fetchone()
        except:
            in_order = None

        if in_order:
            messagebox.showerror("Ошибка", "Товар присутствует в заказе! Удалить нельзя.")
            cursor.close()
            conn.close()
            return

        if messagebox.askyesno("Вопрос", "Удалить этот товар?"):
            if photo_data["old_path"] and os.path.exists(photo_data["old_path"]) and photo_data[
                "old_path"] != "picture.png":
                try:
                    os.remove(photo_data["old_path"])
                except:
                    pass
            cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
            conn.commit()
            messagebox.showinfo("Успех", "Товар удален.")
            update_catalog()
            edit_window.destroy()
        cursor.close()
        conn.close()

    tk.Button(edit_window, text="Сохранить изменения", bg="green", fg="white", font=("Arial", 10, "bold"),
              command=save_action).pack(pady=10)
    if product_id:
        tk.Button(edit_window, text="Удалить товар", bg="red", fg="white", command=delete_action).pack()


# ==============================================================================
# БЛОК 6. ОКНО АВТОРИЗАЦИИ (Стартовая точка)
# ==============================================================================
def run_login_auth():
    global current_user_role

    login_root = tk.Tk()
    login_root.title("Авторизация")
    login_root.geometry("350x250")
    login_root.resizable(False, False)

    tk.Label(login_root, text="Вход в систему", font=("Arial", 14, "bold")).pack(pady=15)
    tk.Label(login_root, text="Логин:").pack()
    ent_login = tk.Entry(login_root, width=30)
    ent_login.pack()
    tk.Label(login_root, text="Пароль:").pack()
    ent_password = tk.Entry(login_root, show="*", width=30)
    ent_password.pack()

    def check_auth():
        global current_user_role
        l = ent_login.get().strip()
        p = ent_password.get().strip()

        if not l or not p:
            messagebox.showwarning("Внимание", "Заполните все поля!")
            return

        try:
            conn = get_connect()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT u.id, r.name FROM users u 
                LEFT JOIN roles r ON u.role_id = r.id WHERE u.login = %s AND u.password = %s
            """, (l, p))
            user = cursor.fetchone()
            cursor.close()
            conn.close()

            if user:
                current_user_role = user[1].lower() if user[1] else "гость"
                messagebox.showinfo("Успех", f"Роль: {current_user_role.upper()}")
                login_root.destroy()  # Закрываем окно входа
                create_catalog_window()  # Открываем каталог
            else:
                messagebox.showerror("Ошибка", "Неверный логин или пароль!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Нет связи с БД:\n{e}")

    tk.Button(login_root, text="Войти", bg="green", fg="white", command=check_auth).pack(pady=15)

    def login_as_guest():
        global current_user_role
        current_user_role = "гость"  # Жестко ставим роль гостя
        login_root.destroy()  # Закрываем вход
        create_catalog_window()  # Открываем каталог

    tk.Button(login_root, text="Войти как гость", bg="gray", fg="white", width=15, command=login_as_guest).pack(pady=5)
    login_root.mainloop()


if __name__ == "__main__":
    run_login_auth()