#!/usr/bin/env python3
"""
Kontrol 7: Excel dosyasının içeriğini kontrol et
"""
import pandas as pd
import sys

try:
    # Excel dosyasını oku
    df = pd.read_excel('data/replit_katalog_upload_07.07.2025.xlsx')
    print(f"Excel dosyası satır sayısı: {len(df)}")
    print(f"Excel dosyası kolon sayısı: {len(df.columns)}")
    print(f"Kolonlar: {list(df.columns)}")
    print("\nİlk 3 satır:")
    print(df.head(3).to_string())
except Exception as e:
    print(f"Excel okuma hatası: {e}")