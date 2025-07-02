"""
Smart B2B Chatbot Service for Karaca UK Product Catalog
Provides intelligent product recommendations and answers customer queries
Enhanced with conversation history, rich formatting, and user personalization
"""

import openai
import os
import logging
from models import Product, db, Customer
from sqlalchemy import text, desc, asc
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from flask_login import current_user

# Configure logging
logging.basicConfig(level=logging.INFO)

class B2BChatbotService:
    def __init__(self):
        self.client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        self.model = "gpt-4o"  # Use the latest GPT-4o model
        # In-memory session storage for conversation history
        # In production, consider using Redis or database for persistence
        self.conversation_history = {}
        self.session_timeout = 3600  # 1 hour session timeout
        
    def process_chat_message(self, message, sku=None, language='tr', session_id=None, user_id=None, 
                            response_format='text', customer_profile=None):
        """
        Enhanced chat message processing with conversation history and personalization
        
        Args:
            message: User's message
            sku: Optional product SKU for context
            language: Response language ('tr' or 'en')
            session_id: Session identifier for conversation history
            user_id: User identifier for personalization
            response_format: 'text', 'markdown', or 'json'
            customer_profile: User profile for personalization
        """
        try:
            # Generate session_id if not provided
            if not session_id:
                session_id = user_id or f"anon_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            # Get or create conversation history
            conversation = self._get_conversation_history(session_id)
            
            # Add user message to history
            conversation.append({"role": "user", "content": message})
            
            # Get customer profile if user is authenticated
            if not customer_profile and user_id:
                customer_profile = self._get_customer_profile(user_id)
            
            # Process message with context
            if sku:
                response = self._handle_product_specific_query(
                    message, sku, language, conversation, customer_profile, response_format
                )
            else:
                response = self._handle_general_query(
                    message, language, conversation, customer_profile, response_format
                )
            
            # Add assistant response to history
            if response.get('success'):
                conversation.append({
                    "role": "assistant", 
                    "content": response.get('response', response.get('data', ''))
                })
                self._save_conversation_history(session_id, conversation)
            
            return response
                
        except Exception as e:
            logging.error(f"Error processing chat message: {e}")
            error_message = "Özür dilerim, şu anda teknik bir sorun yaşıyorum. Lütfen daha sonra tekrar deneyin." if language == 'tr' else "I'm sorry, I'm having trouble processing your request right now. Please try again later."
            return {
                'success': False,
                'response': error_message,
                'error': str(e)
            }
    
    def _get_conversation_history(self, session_id: str) -> List[Dict]:
        """Get conversation history for a session"""
        now = datetime.now()
        
        # Clean up expired sessions
        expired_sessions = []
        for sid, data in self.conversation_history.items():
            if now - data['last_activity'] > timedelta(seconds=self.session_timeout):
                expired_sessions.append(sid)
        
        for sid in expired_sessions:
            del self.conversation_history[sid]
        
        # Get or create session
        if session_id not in self.conversation_history:
            self.conversation_history[session_id] = {
                'messages': [],
                'last_activity': now
            }
        
        # Update last activity
        self.conversation_history[session_id]['last_activity'] = now
        
        return self.conversation_history[session_id]['messages']
    
    def _save_conversation_history(self, session_id: str, messages: List[Dict]):
        """Save conversation history for a session"""
        if session_id in self.conversation_history:
            self.conversation_history[session_id]['messages'] = messages[-20:]  # Keep last 20 messages
            self.conversation_history[session_id]['last_activity'] = datetime.now()
    
    def _get_customer_profile(self, user_id: str) -> Optional[Dict]:
        """Get customer profile for personalization"""
        try:
            if user_id.isdigit():
                customer = Customer.query.get(int(user_id))
            else:
                customer = Customer.query.filter_by(email=user_id).first()
            
            if customer:
                return {
                    'name': customer.contact_person,
                    'company': customer.company_name,
                    'email': customer.email,
                    'language': 'tr'  # Default language, could be stored in customer model
                }
        except Exception as e:
            logging.error(f"Error getting customer profile: {e}")
        
        return None
    
    def _build_system_prompt(self, language: str, customer_profile: Optional[Dict] = None, 
                            response_format: str = 'text') -> str:
        """Build enhanced system prompt with personalization and formatting instructions"""
        
        # Base system prompt
        if language == 'tr':
            base_prompt = """Sen Karaca UK ürünleri için uzman B2B satış asistanısın. İşletme müşterilerine yardımcı oluyorsun."""
        else:
            base_prompt = """You are an expert B2B sales assistant for Karaca UK products, helping business customers."""
        
        # Add customer personalization
        if customer_profile:
            if language == 'tr':
                base_prompt += f"""
                
MÜŞTERİ BİLGİLERİ:
- Ad: {customer_profile.get('name', 'Değerli Müşteri')}
- Şirket: {customer_profile.get('company', 'Bilinmiyor')}
- E-posta: {customer_profile.get('email', '')}

Müşteriyi ismiyle karşıla ve şirket bağlamında öneriler sun."""
            else:
                base_prompt += f"""
                
CUSTOMER PROFILE:
- Name: {customer_profile.get('name', 'Valued Customer')}
- Company: {customer_profile.get('company', 'Unknown')}
- Email: {customer_profile.get('email', '')}

Address the customer by name and provide recommendations in their business context."""
        
        # Add formatting instructions
        if response_format == 'markdown':
            if language == 'tr':
                base_prompt += """

FORMATLAAMA KURALLARI:
- Ürün adlarını **kalın** yapın
- Fiyatları £ sembolü ile belirtin
- SKU ve kategoriyi açıkça belirtin
- Ürün linki varsa [Detaylı İncele](link) formatında ekleyin
- Best seller ürünlerde ⭐ emojisi kullanın
- Markdown formatında yanıt verin"""
            else:
                base_prompt += """

FORMATTING RULES:
- Make product names **bold**
- Include £ symbol for prices
- Clearly state SKU and category
- Add product links as [View Details](link) if available
- Use ⭐ emoji for best seller products
- Respond in Markdown format"""
                
        elif response_format == 'json':
            base_prompt += """

RESPONSE FORMAT: Return response as valid JSON with this structure:
{
  "response_text": "Your text response",
  "products": [
    {
      "title": "Product Name",
      "sku": "SKU123",
      "price": "£99.99",
      "category": "Category Name",
      "is_best_seller": true/false,
      "description": "Brief description",
      "link": "product_url"
    }
  ]
}"""
        
        return base_prompt
    
    def _handle_product_specific_query(self, message, sku, language='tr', conversation=None, 
                                      customer_profile=None, response_format='text'):
        """
        Handle queries about a specific product with conversation history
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
            
            # Create enhanced system prompt with personalization and formatting
            system_prompt = self._build_system_prompt(language, customer_profile, response_format)
            
            # Add product-specific instructions
            if language == 'tr':
                system_prompt += """

Bu belirli ürün hakkında sorular yanıtlıyorsun:
- Ürün özelliklerini detaylı açıkla
- Fiyatlandırma ve kar marjı bilgilerini vurgula
- İşletme müşterileri için değer önerisi sun
- Yeniden satış stratejileri öner"""
            else:
                system_prompt += """

You're answering questions about this specific product:
- Explain product features in detail
- Highlight pricing and profit margin information
- Provide value proposition for business customers
- Suggest resale strategies"""
            
            # Prepare messages with conversation history
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history if available
            if conversation:
                messages.extend(conversation[:-1])  # Exclude the current message
            
            # Add current product context
            user_prompt = f"""Customer Question: {message}

Product Information:
{product_context}

Please provide a helpful response about this product."""
            
            messages.append({"role": "user", "content": user_prompt})
            
            # Set response format for OpenAI API
            api_params = {
                'model': self.model,
                'messages': messages,
                'max_tokens': 600,
                'temperature': 0.7
            }
            
            if response_format == 'json':
                api_params['response_format'] = {"type": "json_object"}
            
            # Call OpenAI API
            response = self.client.chat.completions.create(**api_params)
            
            response_content = response.choices[0].message.content
            
            # Handle different response formats
            if response_format == 'json':
                try:
                    json_response = json.loads(response_content)
                    return {
                        'success': True,
                        'data': json_response,
                        'format': 'json',
                        'product_context': {
                            'sku': product.sku,
                            'name': product.product_name,
                            'category': product.category
                        }
                    }
                except json.JSONDecodeError:
                    return {
                        'success': True,
                        'response': response_content,
                        'format': 'text',
                        'product_context': {
                            'sku': product.sku,
                            'name': product.product_name,
                            'category': product.category
                        }
                    }
            else:
                return {
                    'success': True,
                    'response': response_content,
                    'format': response_format,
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
    
    def _handle_general_query(self, message, language='tr', conversation=None, 
                            customer_profile=None, response_format='text'):
        """
        Handle general queries about products or recommendations with conversation history
        """
        try:
            # Analyze query intent and get relevant products
            product_data = self._get_relevant_products(message)
            
            # Create enhanced system prompt with personalization and formatting
            system_prompt = self._build_system_prompt(language, customer_profile, response_format)
            
            # Add general query instructions
            if language == 'tr':
                system_prompt += """

GENEL SORULAR İÇİN KURALLAR:
1. Müşteri "best seller", "en çok satan", "popüler" istediğinde SADECE Best Seller ürünleri öner
2. Best Seller ürünler için "⭐ BEST SELLER" belirtin
3. Her ürün için SKU, fiyat, kar marjı, kategori bilgisi verin
4. Yüksek kar marjlı ürünlere odaklanın
5. İşletme değeri vurgulayın"""
            else:
                system_prompt += """

GENERAL QUERY RULES:
1. When customer asks for "best seller", "bestseller", "popular" - ONLY recommend Best Seller products
2. For Best Seller products, clearly state "⭐ BEST SELLER"
3. Always include SKU, price, markup percentage, category for each product
4. Focus on high-margin products for business value
5. Emphasize business value proposition"""
            
            # Prepare messages with conversation history
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history if available (keep last 10 messages)
            if conversation:
                messages.extend(conversation[:-1])  # Exclude current message
            
            # Add current query context
            user_prompt = f"""Customer Question: {message}

Available Products:
{product_data}

Please provide helpful recommendations or answer their question based on the product data."""
            
            messages.append({"role": "user", "content": user_prompt})
            
            # Set response format for OpenAI API
            api_params = {
                'model': self.model,
                'messages': messages,
                'max_tokens': 700,
                'temperature': 0.7
            }
            
            if response_format == 'json':
                api_params['response_format'] = {"type": "json_object"}
            
            # Call OpenAI API
            response = self.client.chat.completions.create(**api_params)
            
            response_content = response.choices[0].message.content
            
            # Handle different response formats
            if response_format == 'json':
                try:
                    json_response = json.loads(response_content)
                    return {
                        'success': True,
                        'data': json_response,
                        'format': 'json'
                    }
                except json.JSONDecodeError:
                    return {
                        'success': True,
                        'response': response_content,
                        'format': 'text'
                    }
            else:
                return {
                    'success': True,
                    'response': response_content,
                    'format': response_format
                }
            
        except Exception as e:
            logging.error(f"Error handling general query: {e}")
            

            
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
        
        # Build product data string with clear Best Seller formatting
        product_lines = []
        for product in products:
            # Create clear status indicator
            status = "⭐ BEST SELLER" if product.is_best_seller else "Regular Product"
            
            # Format product line
            line = f"""• {product.product_name}
  - SKU: {product.sku}
  - Price: £{product.suggested_selling_price:.2f}
  - Markup: {product.markup_percentage:.1f}%
  - Category: {product.category}
  - Status: {status}"""
            
            product_lines.append(line)
        
        return "\n\n".join(product_lines)
    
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
def process_chat_request(message, sku=None, language='tr', session_id=None, user_id=None, 
                        response_format='text', customer_profile=None):
    """
    Enhanced convenience function to process chat requests with conversation history
    """
    chatbot = B2BChatbotService()
    return chatbot.process_chat_message(
        message=message,
        sku=sku,
        language=language,
        session_id=session_id,
        user_id=user_id,
        response_format=response_format,
        customer_profile=customer_profile
    )

def get_chatbot_stats():
    """
    Convenience function to get chatbot statistics
    """
    chatbot = B2BChatbotService()
    return chatbot.get_quick_stats()