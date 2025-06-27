"""
Smart B2B Chatbot Service for Karaca UK Product Catalog
Provides intelligent product recommendations and answers customer queries
"""

import openai
import os
import logging
from models import Product, db
from sqlalchemy import text, desc, asc
import json

# Configure logging
logging.basicConfig(level=logging.INFO)

class B2BChatbotService:
    def __init__(self):
        self.client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        self.model = "gpt-4o"  # Use the latest GPT-4o model
        
    def process_chat_message(self, message, sku=None, language='tr'):
        """
        Process a chat message with optional product context and language preference
        """
        try:
            if sku:
                return self._handle_product_specific_query(message, sku, language)
            else:
                return self._handle_general_query(message, language)
                
        except Exception as e:
            logging.error(f"Error processing chat message: {e}")
            error_message = "Özür dilerim, şu anda teknik bir sorun yaşıyorum. Lütfen daha sonra tekrar deneyin." if language == 'tr' else "I'm sorry, I'm having trouble processing your request right now. Please try again later."
            return {
                'success': False,
                'response': error_message,
                'error': str(e)
            }
    
    def _handle_product_specific_query(self, message, sku, language='tr'):
        """
        Handle queries about a specific product
        """
        try:
            # Get product by SKU
            product = Product.query.filter_by(sku=sku).first()
            
            if not product:
                return {
                    'success': False,
                    'response': f"I couldn't find a product with SKU {sku}. Please check the SKU and try again."
                }
            
            # Build product context
            product_context = self._build_product_context(product)
            
            # Create GPT prompt for product-specific query with language support
            if language == 'tr':
                system_prompt = """Sen Karaca UK ürünleri için yardımcı bir B2B satış asistanısın. Bir işletme müşterisinin sorduğu belirli bir ürün hakkında detaylı bilgiyon var.

Ürün hakkında şu konularda yardımcı, doğru bilgiler sağla:
- Açıklamadaki özellikler ve spesifikasyonlar
- Fiyatlandırma ve kar marjı bilgileri
- Malzeme ve kalite detayları
- İşletme müşterileri için en iyi kullanım alanları
- Yeniden satış için değer önerisi

Samimi, profesyonel ol ve müşterinin bilinçli iş kararları almasına odaklan. Kar marjları veya markup sorulduğunda işletme değerini vurgula. Türkçe yanıt ver."""
            else:
                system_prompt = """You are a helpful B2B sales assistant for Karaca UK products. You have detailed information about a specific product that a business customer is asking about. 

Provide helpful, accurate information about the product including:
- Features and specifications from the description
- Pricing and profit margin information
- Material and quality details
- Best use cases for business customers
- Value proposition for resale

Be conversational, professional, and focus on helping the customer make informed business decisions. If asked about profit margins or markup, emphasize the business value. Respond in English."""

            user_prompt = f"""Customer Question: {message}

Product Information:
{product_context}

Please provide a helpful response about this product."""

            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            
            return {
                'success': True,
                'response': response.choices[0].message.content,
                'product_context': {
                    'sku': product.sku,
                    'name': product.product_name,
                    'category': product.category
                }
            }
            
        except Exception as e:
            logging.error(f"Error handling product-specific query: {e}")
            return {
                'success': False,
                'response': "I'm having trouble accessing product information right now. Please try again later."
            }
    
    def _handle_general_query(self, message, language='tr'):
        """
        Handle general queries about products or recommendations
        """
        try:
            # Analyze query intent and get relevant products
            product_data = self._get_relevant_products(message)
            
            # Create GPT prompt for general query with language support
            if language == 'tr':
                system_prompt = """Sen Karaca UK ürünleri için bilgili bir B2B satış asistanısın. İşletme müşterilerinin ihtiyaçlarına uygun ürünleri bulmalarına ve karlılığı anlamalarına yardımcı oluyorsun.

ÖNEMLİ: Ürün verilerinde "Best Seller" bilgisi bulunur. "BEST SELLER" yazan ürünler özellikle popüler ürünlerdir.

KRİTİK KURALLAR:
1. Müşteri "best seller", "en çok satan", "popüler" ürünler istediğinde, SADECE "Best Seller" etiketli ürünleri öner
2. Best Seller ürünleri için "⭐ BEST SELLER" yazısını açıkça belirt
3. Her ürün için SKU, fiyat, kar marjı ve kategoriyi belirt
4. Yüksek kar marjlı ürünlere odaklan
5. Profesyonel ve yardımcı ol

Türkçe yanıt ver."""
            else:
                system_prompt = """You are a knowledgeable B2B sales assistant for Karaca UK products. You help business customers find the right products for their needs and understand profitability.

IMPORTANT: Product data contains "Best Seller" information. Products marked as "Best Seller" are particularly popular items.

CRITICAL RULES:
1. When customer asks for "best seller", "bestseller", or "popular" products, ONLY recommend products labeled as "Best Seller"
2. For Best Seller products, clearly state "⭐ BEST SELLER" in your recommendation
3. Always mention SKU, price, markup percentage, and category for each product
4. Focus on high-margin products for business value
5. Be professional and helpful

IMPORTANT: You must respond ONLY in English. Do not use Turkish or any other language. All responses must be in English only."""

            user_prompt = f"""Customer Question: {message}

Available Products:
{product_data}

Please provide helpful recommendations or answer their question based on the product data."""

            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=600,
                temperature=0.7
            )
            
            return {
                'success': True,
                'response': response.choices[0].message.content
            }
            
        except Exception as e:
            logging.error(f"Error handling general query: {e}")
            
            # Temporary fallback for quota issues - provide basic recommendations
            if "429" in str(e) or "quota" in str(e).lower():
                # Get some sample products for recommendations
                try:
                    # Check if user is asking about specific categories
                    query_lower = message.lower()
                    category_filter = None
                    
                    if any(word in query_lower for word in ['mug', 'fincan', 'kupa']):
                        category_filter = 'MUG'
                    elif any(word in query_lower for word in ['pasta', 'yemek', 'tabak']):
                        category_filter = 'PASTA TAKIMI'
                    elif any(word in query_lower for word in ['tencere', 'pot', 'cooking']):
                        category_filter = 'TENCERE SETİ'
                    elif any(word in query_lower for word in ['bardak', 'glass', 'cup']):
                        category_filter = 'BARDAK GRUBU'
                    
                    if category_filter:
                        products = Product.query.filter(
                            Product.category == category_filter,
                            Product.markup_percentage > 50
                        ).order_by(Product.markup_percentage.desc()).limit(3).all()
                    else:
                        products = Product.query.filter(Product.markup_percentage > 100).order_by(Product.markup_percentage.desc()).limit(3).all()
                    
                    if products:
                        product_list = "\n".join([f"• {p.product_name} (SKU: {p.sku}) - £{p.suggested_selling_price} - {p.markup_percentage:.1f}% markup" for p in products])
                        
                        if language == 'tr':
                            category_text = f" {category_filter} kategorisinden" if category_filter else ""
                            return {
                                'success': True,
                                'response': f"Merhaba! Ben Karaca UK ürünleri için B2B satış asistanınızım. Size{category_text} en yüksek kar marjlı ürünlerimizi önerebilirim:\n\n{product_list}\n\nDetaylı ürün bilgisi için lütfen daha sonra tekrar deneyin."
                            }
                        else:
                            category_text = f" from {category_filter} category" if category_filter else ""
                            return {
                                'success': True,
                                'response': f"Hello! I'm your B2B sales assistant for Karaca UK products. Here are our highest margin products{category_text}:\n\n{product_list}\n\nFor detailed product information, please try again later."
                            }
                except:
                    pass
                
                # Fallback if database query fails
                if language == 'tr':
                    return {
                        'success': True,
                        'response': "Merhaba! Ben Karaca UK ürünleri için B2B satış asistanınızım. Şu anda sistem yoğunluğu nedeniyle gecikme yaşıyorum. Lütfen daha sonra tekrar deneyin."
                    }
                else:
                    return {
                        'success': True,
                        'response': "Hello! I'm your B2B sales assistant for Karaca UK products. Currently experiencing system load. Please try again later."
                    }
            
            return {
                'success': False,
                'response': "I'm having trouble processing your request right now. Please try again later."
            }
    
    def _build_product_context(self, product):
        """
        Build detailed context string for a specific product
        """
        context_parts = []
        
        # Basic product info
        context_parts.append(f"Product Name: {product.product_name}")
        context_parts.append(f"SKU: {product.sku}")
        context_parts.append(f"Category: {product.category}")
        
        # Pricing information
        context_parts.append(f"Selling Price: £{product.suggested_selling_price:.2f}")
        if product.purchase_price:
            context_parts.append(f"Purchase Price: £{product.purchase_price:.2f}")
            if product.markup_percentage:
                context_parts.append(f"Markup: {product.markup_percentage:.1f}%")
        
        # Best seller status
        if product.is_best_seller:
            context_parts.append("Status: Best Seller ⭐")
        
        # Description if available
        if product.description_raw and product.description_raw != "No description available":
            context_parts.append(f"Description: {product.description_raw}")
        
        # Product link
        if product.product_link:
            context_parts.append(f"Product Page: {product.product_link}")
        
        return "\n".join(context_parts)
    
    def _get_relevant_products(self, message):
        """
        Get relevant products based on the query content
        """
        message_lower = message.lower()
        
        # Initialize base query
        query = Product.query
        
        # Check for specific query types
        if any(word in message_lower for word in ['high', 'highest', 'best', 'most'] + ['profit', 'margin', 'markup']):
            # Query for high markup products
            query = query.filter(Product.markup_percentage.isnot(None)).order_by(desc(Product.markup_percentage))
            limit = 10
            
        elif any(word in message_lower for word in ['best seller', 'bestseller', 'popular', 'top']):
            # Query for best sellers
            query = query.filter(Product.is_best_seller == True).order_by(desc(Product.markup_percentage))
            limit = 15
            
        elif any(word in message_lower for word in ['cheap', 'low', 'affordable', 'budget']):
            # Query for lower priced items
            query = query.filter(Product.suggested_selling_price.isnot(None)).order_by(asc(Product.suggested_selling_price))
            limit = 15
            
        elif any(word in message_lower for word in ['expensive', 'premium', 'luxury', 'high-end']):
            # Query for higher priced items
            query = query.filter(Product.suggested_selling_price.isnot(None)).order_by(desc(Product.suggested_selling_price))
            limit = 10
            
        else:
            # Check for category mentions
            categories = Product.query.with_entities(Product.category).distinct().all()
            category_list = [cat[0].lower() for cat in categories]
            
            mentioned_category = None
            for category in category_list:
                if category.lower() in message_lower:
                    mentioned_category = category
                    break
            
            if mentioned_category:
                query = query.filter(Product.category.ilike(f'%{mentioned_category}%')).order_by(desc(Product.markup_percentage))
                limit = 15
            else:
                # Default to diverse selection
                query = query.order_by(desc(Product.markup_percentage), desc(Product.is_best_seller))
                limit = 20
        
        # Get products
        products = query.limit(limit).all()
        
        # Build product data string
        product_lines = []
        for product in products:
            line_parts = [f"• {product.product_name} (SKU: {product.sku})"]
            line_parts.append(f"£{product.suggested_selling_price:.2f}")
            
            if product.markup_percentage:
                line_parts.append(f"{product.markup_percentage:.1f}% markup")
            
            if product.is_best_seller:
                line_parts.append("⭐ Best Seller")
            
            line_parts.append(f"Category: {product.category}")
            
            product_lines.append(" - ".join(line_parts))
        
        return "\n".join(product_lines)
    
    def get_quick_stats(self):
        """
        Get quick statistics for chatbot context
        """
        try:
            total_products = Product.query.count()
            best_sellers = Product.query.filter(Product.is_best_seller == True).count()
            
            # Get highest markup product
            highest_markup = Product.query.filter(Product.markup_percentage.isnot(None)).order_by(desc(Product.markup_percentage)).first()
            
            # Get most popular categories
            categories = db.session.execute(text("""
                SELECT category, COUNT(*) as count 
                FROM products 
                GROUP BY category 
                ORDER BY count DESC 
                LIMIT 5
            """)).fetchall()
            
            return {
                'total_products': total_products,
                'best_sellers': best_sellers,
                'highest_markup': {
                    'product': highest_markup.product_name if highest_markup else None,
                    'markup': highest_markup.markup_percentage if highest_markup else None
                },
                'top_categories': [{'category': cat[0], 'count': cat[1]} for cat in categories]
            }
            
        except Exception as e:
            logging.error(f"Error getting quick stats: {e}")
            return {}

# Convenience functions
def process_chat_request(message, sku=None, language='tr'):
    """
    Convenience function to process chat requests
    """
    chatbot = B2BChatbotService()
    return chatbot.process_chat_message(message, sku, language)

def get_chatbot_stats():
    """
    Convenience function to get chatbot statistics
    """
    chatbot = B2BChatbotService()
    return chatbot.get_quick_stats()