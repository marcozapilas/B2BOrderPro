"""
Test suite for B2B Chatbot Service
Tests conversation history, product recommendations, and various response formats
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from chatbot_service import B2BChatbotService, process_chat_request
from models import Product, Customer, db
from app import app


class TestB2BChatbotService:
    """Test cases for B2B Chatbot Service"""
    
    @patch('chatbot_service.openai.OpenAI')
    def setup_method(self, method, mock_openai):
        """Setup test environment"""
        self.app = app
        self.app_context = self.app.app_context()
        self.app_context.push()
        
        # Mock OpenAI client
        self.mock_client = Mock()
        mock_openai.return_value = self.mock_client
        
        # Mock OpenAI response
        self.mock_response = Mock()
        self.mock_response.choices = [Mock()]
        self.mock_response.choices[0].message.content = "Test response from AI"
        self.mock_client.chat.completions.create.return_value = self.mock_response
        
        # Initialize chatbot service
        self.chatbot = B2BChatbotService()
        
        # Create test data
        self.setup_test_data()
    
    def teardown_method(self, method):
        """Cleanup test environment"""
        self.app_context.pop()
    
    def setup_test_data(self):
        """Create test products and customers"""
        # Test product with valid SKU
        self.test_product = Product(
            sku='TEST123',
            product_name='Test Product',
            suggested_selling_price=99.99,
            purchase_price=49.99,
            markup_percentage=100.0,
            category='Test Category',
            is_best_seller=True,
            description_raw='Test product description',
            product_link='https://test.com/product',
            sheet_name='General Products'
        )
        
        # Test customer
        self.test_customer = Customer(
            id=1,
            company_name='Test Company',
            contact_person='John Doe',
            email='john@test.com'
        )
    
    @patch('chatbot_service.Product')
    def test_product_specific_query_success(self, mock_product_query):
        """Test successful product-specific query"""
        # Mock product query
        mock_product_query.query.filter_by.return_value.first.return_value = self.test_product
        
        # Test message
        message = "Tell me about this product's features"
        
        # Process message
        result = self.chatbot.process_chat_message(
            message=message,
            sku='TEST123',
            language='en',
            session_id='test_session'
        )
        
        # Assertions
        assert result['success'] == True
        assert 'response' in result
        assert result['product_context']['sku'] == 'TEST123'
        assert result['product_context']['name'] == 'Test Product'
        
        # Verify OpenAI API was called
        self.mock_client.chat.completions.create.assert_called_once()
        
        # Check conversation history
        history = self.chatbot._get_conversation_history('test_session')
        assert len(history) == 2  # User message + Assistant response
        assert history[0]['role'] == 'user'
        assert history[1]['role'] == 'assistant'
    
    @patch('chatbot_service.Product')
    def test_product_specific_query_invalid_sku(self, mock_product_query):
        """Test product query with invalid SKU"""
        # Mock product not found
        mock_product_query.query.filter_by.return_value.first.return_value = None
        
        # Test message
        message = "Tell me about this product"
        
        # Process message
        result = self.chatbot.process_chat_message(
            message=message,
            sku='INVALID123',
            language='en'
        )
        
        # Assertions
        assert result['success'] == False
        assert "couldn't find a product" in result['response']
    
    @patch('chatbot_service.Product')
    def test_general_query_success(self, mock_product_query):
        """Test successful general query"""
        # Mock product query for general recommendations
        mock_query = Mock()
        mock_query.limit.return_value.all.return_value = [self.test_product]
        mock_product_query.query.order_by.return_value = mock_query
        mock_product_query.query.with_entities.return_value.distinct.return_value.all.return_value = [('Test Category',)]
        mock_product_query.query.count.return_value = 1
        mock_product_query.query.filter.return_value.count.return_value = 1
        mock_product_query.query.filter.return_value.order_by.return_value.first.return_value = self.test_product
        
        # Test message
        message = "Show me your best selling products"
        
        # Process message
        result = self.chatbot.process_chat_message(
            message=message,
            language='en',
            session_id='test_session_2'
        )
        
        # Assertions
        assert result['success'] == True
        assert 'response' in result
        
        # Verify OpenAI API was called
        self.mock_client.chat.completions.create.assert_called()
    
    def test_conversation_history_management(self):
        """Test conversation history storage and retrieval"""
        session_id = 'test_history_session'
        
        # Get initial empty history
        history = self.chatbot._get_conversation_history(session_id)
        assert len(history) == 0
        
        # Add messages to history
        history.append({"role": "user", "content": "Hello"})
        history.append({"role": "assistant", "content": "Hi there!"})
        
        # Save history
        self.chatbot._save_conversation_history(session_id, history)
        
        # Retrieve history
        retrieved_history = self.chatbot._get_conversation_history(session_id)
        assert len(retrieved_history) == 2
        assert retrieved_history[0]['content'] == "Hello"
        assert retrieved_history[1]['content'] == "Hi there!"
    
    @patch('chatbot_service.Customer')
    def test_customer_profile_integration(self, mock_customer_query):
        """Test customer profile personalization"""
        # Mock customer query
        mock_customer_query.query.get.return_value = self.test_customer
        
        # Get customer profile
        profile = self.chatbot._get_customer_profile('1')
        
        # Assertions
        assert profile is not None
        assert profile['name'] == 'John Doe'
        assert profile['company'] == 'Test Company'
        assert profile['email'] == 'john@test.com'
    
    def test_markdown_response_format(self):
        """Test markdown response format"""
        # Mock successful response with markdown
        self.mock_response.choices[0].message.content = "**Test Product** - £99.99"
        
        with patch('chatbot_service.Product') as mock_product:
            mock_product.query.filter_by.return_value.first.return_value = self.test_product
            
            result = self.chatbot.process_chat_message(
                message="Tell me about this product",
                sku='TEST123',
                response_format='markdown'
            )
            
            assert result['success'] == True
            assert result['format'] == 'markdown'
            assert '**' in result['response']  # Markdown formatting
    
    def test_json_response_format(self):
        """Test JSON response format"""
        # Mock JSON response from OpenAI
        json_response = {
            "response_text": "Here are the products",
            "products": [
                {
                    "title": "Test Product",
                    "sku": "TEST123",
                    "price": "£99.99",
                    "category": "Test Category",
                    "is_best_seller": True,
                    "description": "Test description",
                    "link": "https://test.com/product"
                }
            ]
        }
        self.mock_response.choices[0].message.content = json.dumps(json_response)
        
        with patch('chatbot_service.Product') as mock_product:
            mock_product.query.filter_by.return_value.first.return_value = self.test_product
            
            result = self.chatbot.process_chat_message(
                message="Tell me about this product",
                sku='TEST123',
                response_format='json'
            )
            
            assert result['success'] == True
            assert result['format'] == 'json'
            assert 'data' in result
            assert result['data']['products'][0]['sku'] == 'TEST123'
    
    def test_system_prompt_building(self):
        """Test system prompt building with personalization"""
        customer_profile = {
            'name': 'John Doe',
            'company': 'Test Company',
            'email': 'john@test.com'
        }
        
        # Test Turkish prompt with customer profile
        prompt = self.chatbot._build_system_prompt('tr', customer_profile, 'markdown')
        
        assert 'John Doe' in prompt
        assert 'Test Company' in prompt
        assert 'FORMATLAAMA KURALLARI' in prompt
        assert '**kalın**' in prompt
        
        # Test English prompt
        prompt_en = self.chatbot._build_system_prompt('en', customer_profile, 'json')
        
        assert 'John Doe' in prompt_en
        assert 'Test Company' in prompt_en
        assert 'RESPONSE FORMAT' in prompt_en
        assert 'valid JSON' in prompt_en

    @patch('chatbot_service.openai.OpenAI')
    def test_openai_api_error_handling(self, mock_openai):
        """Test OpenAI API error handling"""
        # Mock OpenAI API error
        mock_client = Mock()
        mock_openai.return_value = mock_client
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        
        chatbot = B2BChatbotService()
        
        result = chatbot.process_chat_message("Test message", language='en')
        
        assert result['success'] == False
        assert 'error' in result
        assert "I'm sorry" in result['response']

    def test_convenience_function(self):
        """Test convenience function with enhanced parameters"""
        with patch('chatbot_service.B2BChatbotService') as mock_chatbot:
            mock_instance = Mock()
            mock_chatbot.return_value = mock_instance
            mock_instance.process_chat_message.return_value = {'success': True, 'response': 'Test'}
            
            result = process_chat_request(
                message="Test message",
                sku="TEST123",
                language='tr',
                session_id='test_session',
                user_id='1',
                response_format='markdown'
            )
            
            # Verify chatbot was called with correct parameters
            mock_instance.process_chat_message.assert_called_once_with(
                message="Test message",
                sku="TEST123",
                language='tr',
                session_id='test_session',
                user_id='1',
                response_format='markdown',
                customer_profile=None
            )


# Integration tests
class TestChatbotIntegration:
    """Integration tests for chatbot service"""
    
    def test_full_conversation_flow(self):
        """Test a complete conversation flow"""
        with patch('chatbot_service.openai.OpenAI') as mock_openai:
            # Setup mock
            mock_client = Mock()
            mock_openai.return_value = mock_client
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = "Great question! Here are some recommendations..."
            mock_client.chat.completions.create.return_value = mock_response
            
            chatbot = B2BChatbotService()
            session_id = 'integration_test_session'
            
            # First message
            result1 = chatbot.process_chat_message(
                "Hello, I'm looking for kitchen products",
                session_id=session_id,
                language='en'
            )
            
            assert result1['success'] == True
            
            # Second message (should include history)
            result2 = chatbot.process_chat_message(
                "What about high-margin products?",
                session_id=session_id,
                language='en'
            )
            
            assert result2['success'] == True
            
            # Check conversation history
            history = chatbot._get_conversation_history(session_id)
            assert len(history) == 4  # 2 user messages + 2 assistant responses


if __name__ == '__main__':
    pytest.main([__file__, '-v'])