import os
import json
import re
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

# Скрипт проверит оба варианта расширения файла
FILE_NAME = 'wishlist.xlsx' 
CSV_FALLBACK = 'wishlist.csv'

def load_status():
    if not os.path.exists('status.json'):
        return {}
    with open('status.json', 'r', encoding='utf-8') as f:
        return json.load(f)

def save_status(status):
    with open('status.json', 'w', encoding='utf-8') as f:
        json.dump(status, f, ensure_ascii=False, indent=4)

def parse_wish_item(raw_text):
    """
    Автоматически вытаскивает из строки название, артикул и генерирует ссылку
    """
    raw_text = str(raw_text).strip()
    # Регулярное выражение для поиска артикула и маркетплейса в скобках
    match = re.search(r'^(.*?)\s+(\d+)\s*\((озон|вб|wb|ozon)\)(.*)$', raw_text, re.IGNORECASE)
    
    if match:
        title = match.group(1).strip()
        sku = match.group(2).strip()
        market_str = match.group(3).lower()
        extra = match.group(4).strip()
        
        if extra:
            title += f" {extra}"
            
        if 'озон' in market_str or 'ozon' in market_str:
            link = f"https://www.ozon.ru/product/{sku}/"
            market = "Ozon"
        else:
            link = f"https://www.wildberries.ru/catalog/{sku}/detail.aspx"
            market = "Wildberries"
            
        return title, link, market
    else:
        # Если это обычный текст без маркетплейса (например, про шоколадную пасту)
        return raw_text, "", ""

@app.route('/')
def index():
    # Загружаем данные из файла таблицы
    raw_items = []
    if os.path.exists(FILE_NAME):
        df = pd.read_excel(FILE_NAME, header=None)
        raw_items = df[0].dropna().tolist()
    elif os.path.exists(CSV_FALLBACK):
        df = pd.read_csv(CSV_FALLBACK, header=None)
        raw_items = df[0].dropna().tolist()
    else:
        # Демо-данные, если файла вообще нет рядом
        raw_items = ["Пример подарка 123456 (вб)", "Шоколадная паста без артикула"]

    status_data = load_status()
    wishes = []
    
    for idx, item in enumerate(raw_items):
        # Игнорируем технические заголовки, если они попали в массив
        if str(item).startswith('Unnamed:'):
            continue
            
        title, link, market = parse_wish_item(item)
        wish_id = str(idx) # Используем индекс строки как уникальный ID
        
        wishes.append({
            'id': wish_id,
            'title': title,
            'link': link,
            'market': market,
            'booked': status_data.get(wish_id, {}).get('booked', False),
            'booked_by': status_data.get(wish_id, {}).get('booked_by', '')
        })
        
    return render_template('index.html', wishes=wishes)

@app.route('/book/<wish_id>', methods=['POST'])
def book(wish_id):
    status_data = load_status()
    name = request.form.get('name', '').strip()
    
    if not name:
        name = "Анонимный друг"
        
    # Переключаем бронь: если забронировано — освобождаем, если свободно — занимаем
    if wish_id in status_data and status_data[wish_id].get('booked'):
        status_data[wish_id] = {'booked': False, 'booked_by': ''}
    else:
        status_data[wish_id] = {'booked': True, 'booked_by': name}
        
    save_status(status_data)
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)