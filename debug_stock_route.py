#!/usr/bin/env python3

# Temporary debug route to test stock display
from app import app, db
from routes import *
from stock_manager import StockManager

@app.route('/debug-stock')
def debug_stock():
    """Debug route to test stock display for specific SKUs"""
    
    # Test SKUs with 5-10 stock
    test_skus = ["1000156953001", "1000157694001", "1000158719001"]
    
    # Get products for these SKUs
    products = Product.query.filter(Product.sku.in_(test_skus)).all()
    
    debug_data = []
    
    for product in products:
        stock_info = StockManager.get_stock_display_info(product.sku)
        
        # Convert product to dict like in main route
        product_dict = {
            'id': product.id,
            'sku': product.sku,
            'product_name': product.product_name,
            'category': product.category,
            'sheet_name': product.sheet_name,
            'suggested_selling_price': float(product.suggested_selling_price),
            'price': float(product.suggested_selling_price),
            'purchase_price': float(product.purchase_price) if product.purchase_price else 0,
            'markup_percentage': product.markup_percentage if product.markup_percentage else 0,
            'image_url': product.image_url if product.image_url else '/static/no-image.svg',
            'product_link': product.product_link if product.product_link else '#',
            'is_best_seller': product.is_best_seller if hasattr(product, 'is_best_seller') else False,
            'stock_info': stock_info
        }
        
        debug_data.append({
            'product': product_dict,
            'raw_stock_info': stock_info,
            'has_display_text': bool(stock_info.get('display_text')),
            'status': stock_info.get('status'),
            'css_class': stock_info.get('css_class')
        })
    
    debug_html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Stock Debug</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
    .stock-status {{
        padding: 5px 10px;
        margin: 5px 0;
        border-radius: 4px;
        font-size: 0.9em;
        font-weight: bold;
    }}
    </style>
</head>
<body>
<div class="container mt-4">
    <h1>Stock Display Debug</h1>
    
    {chr(10).join([f'''
    <div class="card mb-3">
        <div class="card-header">
            <h5>SKU: {item["product"]["sku"]} - {item["product"]["product_name"]}</h5>
        </div>
        <div class="card-body">
            <p><strong>Raw stock_info:</strong> {item["raw_stock_info"]}</p>
            <p><strong>Has display_text:</strong> {item["has_display_text"]}</p>
            <p><strong>Status:</strong> {item["status"]}</p>
            <p><strong>CSS class:</strong> {item["css_class"]}</p>
            
            <h6>Template Test:</h6>
            {'<div class="stock-status ' + item["raw_stock_info"].get("css_class", "") + '">' if item["has_display_text"] else '<p>No display text</p>'}
            {('<i class="fas fa-exclamation-triangle me-1"></i>' + item["raw_stock_info"].get("display_text", "")) if item["status"] == "low_stock" else ""}
            {'</div>' if item["has_display_text"] else ""}
        </div>
    </div>
    ''' for item in debug_data])}
</div>
</body>
</html>
    """
    
    return debug_html

# Add the route
if __name__ == "__main__":
    with app.app_context():
        print("Debug route registered at /debug-stock")