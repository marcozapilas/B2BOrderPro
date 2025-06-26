/**
 * B2B Chatbot Assistant for Karaca UK Products
 * Provides intelligent product recommendations and support
 */

class B2BChatbot {
    constructor() {
        this.isOpen = false;
        this.currentProductSku = null;
        this.messages = [];
        this.isTyping = false;
        this.language = 'tr'; // Default to Turkish
        this.translations = {
            tr: {
                title: 'B2B Asistan',
                productTitle: 'Ürün Asistanı',
                welcome: '<strong>Merhaba! Ben B2B satış asistanınızım.</strong><br><br>Size şu konularda yardımcı olabilirim:<ul style="margin: 10px 0; padding-left: 20px;"><li>Ürün özellikleri ve spesifikasyonları</li><li>Fiyatlandırma ve kar marjı analizi</li><li>En çok satan ürün önerileri</li><li>Ürün karşılaştırmaları</li></ul>Bugün size nasıl yardımcı olabilirim?',
                placeholder: 'Ürünler, fiyatlandırma veya öneriler hakkında sorun...',
                typing: 'Asistan yazıyor',
                productContext: ' hakkında sorularınızda size yardımcı olmak için buradayım. Özellikler, malzemeler, fiyatlandırma veya benzer ürünlerle karşılaştırma konularında sorularınızı sorabilirsiniz.',
                languagePrompt: 'Dil seçin / Choose Language:'
            },
            en: {
                title: 'B2B Assistant',
                productTitle: 'Product Assistant',
                welcome: '<strong>Hello! I\'m your B2B sales assistant.</strong><br><br>I can help you with:<ul style="margin: 10px 0; padding-left: 20px;"><li>Product features and specifications</li><li>Pricing and profit margin analysis</li><li>Best seller recommendations</li><li>Product comparisons</li></ul>How can I assist you today?',
                placeholder: 'Ask about products, pricing, or recommendations...',
                typing: 'Assistant is typing',
                productContext: '. Feel free to ask about its features, materials, pricing, or how it compares to similar products.',
                languagePrompt: 'Choose Language / Dil seçin:'
            }
        };
        this.init();
    }

    init() {
        this.createChatModal();
        this.createGeneralChatButton();
        this.bindEvents();
    }

    createChatModal() {
        const modalHTML = `
            <div id="chatOverlay" class="chat-overlay">
                <div id="chatModal" class="chat-modal">
                    <div class="chat-header">
                        <h5 id="chatTitle">
                            <i class="fas fa-robot me-2"></i>B2B Asistan
                        </h5>
                        <button class="chat-close" onclick="chatbot.closeChat()">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    
                    <div id="languageSelector" class="language-selector">
                        <div class="language-prompt">${this.translations.tr.languagePrompt}</div>
                        <div class="language-buttons">
                            <button class="language-btn active" data-lang="tr" onclick="chatbot.setLanguage('tr')">
                                🇹🇷 Türkçe
                            </button>
                            <button class="language-btn" data-lang="en" onclick="chatbot.setLanguage('en')">
                                🇬🇧 English
                            </button>
                        </div>
                    </div>
                    
                    <div id="productContext" class="product-context-info" style="display: none;">
                        <div class="product-name" id="contextProductName"></div>
                        <div class="product-details" id="contextProductDetails"></div>
                    </div>
                    
                    <div class="chat-messages" id="chatMessages">
                        <div class="chat-message assistant">
                            <div class="message-bubble assistant">
                                <div class="assistant-intro" id="welcomeMessage">
                                    ${this.translations.tr.welcome}
                                </div>
                            </div>
                            <div class="message-time">${this.getCurrentTime()}</div>
                        </div>
                    </div>
                    
                    <div class="chat-input-container">
                        <div class="chat-input-group">
                            <textarea id="chatInput" class="chat-input" 
                                     placeholder="${this.translations.tr.placeholder}" 
                                     rows="1"></textarea>
                            <button id="chatSendButton" class="chat-send-button" onclick="chatbot.sendMessage()">
                                <i class="fas fa-paper-plane"></i>
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.insertAdjacentHTML('beforeend', modalHTML);
    }

    createGeneralChatButton() {
        const buttonHTML = `
            <button class="general-chat-button" onclick="chatbot.openGeneralChat()" title="Chat with B2B Assistant">
                <i class="fas fa-comments"></i>
            </button>
        `;
        
        document.body.insertAdjacentHTML('beforeend', buttonHTML);
    }

    bindEvents() {
        // Enter key to send message
        document.getElementById('chatInput').addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // Auto-resize textarea
        document.getElementById('chatInput').addEventListener('input', (e) => {
            e.target.style.height = 'auto';
            e.target.style.height = Math.min(e.target.scrollHeight, 100) + 'px';
        });

        // Close chat on overlay click
        document.getElementById('chatOverlay').addEventListener('click', (e) => {
            if (e.target.id === 'chatOverlay') {
                this.closeChat();
            }
        });
    }

    openProductChat(productSku, productName, productDetails) {
        this.currentProductSku = productSku;
        
        // Update chat title and context
        document.getElementById('chatTitle').innerHTML = 
            `<i class="fas fa-robot me-2"></i>${this.translations[this.language].productTitle}`;
        
        // Show product context
        const contextDiv = document.getElementById('productContext');
        document.getElementById('contextProductName').textContent = productName;
        document.getElementById('contextProductDetails').textContent = productDetails;
        contextDiv.style.display = 'block';
        
        this.openChat();
        
        // Show language selector initially
        document.getElementById('languageSelector').style.display = 'block';
        
        // Add context message after language selection
        // This will be handled by the setLanguage function
    }

    openGeneralChat() {
        this.currentProductSku = null;
        
        // Update chat title
        document.getElementById('chatTitle').innerHTML = 
            `<i class="fas fa-robot me-2"></i>B2B Assistant`;
        
        // Hide product context
        document.getElementById('productContext').style.display = 'none';
        
        this.openChat();
    }

    openChat() {
        this.isOpen = true;
        document.getElementById('chatOverlay').style.display = 'block';
        document.getElementById('chatModal').style.display = 'block';
        
        // Focus on input
        setTimeout(() => {
            document.getElementById('chatInput').focus();
        }, 100);
        
        // Scroll to bottom
        this.scrollToBottom();
    }

    closeChat() {
        this.isOpen = false;
        document.getElementById('chatOverlay').style.display = 'none';
        document.getElementById('chatModal').style.display = 'none';
    }

    async sendMessage() {
        const input = document.getElementById('chatInput');
        const message = input.value.trim();
        
        if (!message || this.isTyping) return;
        
        // Add user message
        this.addMessage('user', message);
        input.value = '';
        input.style.height = 'auto';
        
        // Show typing indicator
        this.showTyping();
        
        try {
            // Prepare request
            const requestBody = {
                message: message,
                language: this.language
            };
            
            if (this.currentProductSku) {
                requestBody.sku = this.currentProductSku;
            }
            
            // Send to backend
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(requestBody)
            });
            
            const data = await response.json();
            
            // Hide typing indicator
            this.hideTyping();
            
            if (data.success) {
                this.addMessage('assistant', data.response);
            } else {
                this.addMessage('assistant', 
                    "I apologize, but I'm having trouble processing your request right now. Please try again later."
                );
            }
            
        } catch (error) {
            console.error('Chat error:', error);
            this.hideTyping();
            this.addMessage('assistant', 
                "I'm experiencing technical difficulties. Please try again in a moment."
            );
        }
    }

    addMessage(sender, content) {
        const messagesContainer = document.getElementById('chatMessages');
        const time = this.getCurrentTime();
        
        const messageHTML = `
            <div class="chat-message ${sender}">
                <div class="message-bubble ${sender}">
                    ${content}
                </div>
                <div class="message-time">${time}</div>
            </div>
        `;
        
        messagesContainer.insertAdjacentHTML('beforeend', messageHTML);
        this.messages.push({ sender, content, time });
        this.scrollToBottom();
    }

    setLanguage(lang) {
        this.language = lang;
        
        // Update UI elements
        document.getElementById('chatTitle').innerHTML = 
            `<i class="fas fa-robot me-2"></i>${this.translations[lang].title}`;
        
        document.getElementById('chatInput').placeholder = 
            this.translations[lang].placeholder;
            
        document.getElementById('welcomeMessage').innerHTML = 
            this.translations[lang].welcome;
        
        // Update language button states
        document.querySelectorAll('.language-btn').forEach(btn => {
            btn.classList.remove('active');
            if (btn.dataset.lang === lang) {
                btn.classList.add('active');
            }
        });
        
        // Hide language selector after selection
        document.getElementById('languageSelector').style.display = 'none';
        
        // If product context exists, update it
        if (this.currentProductSku && document.getElementById('productContext').style.display !== 'none') {
            const productName = document.getElementById('contextProductName').textContent;
            this.addMessage('assistant', 
                `${productName}${this.translations[lang].productContext}`
            );
        }
    }

    showTyping() {
        this.isTyping = true;
        const messagesContainer = document.getElementById('chatMessages');
        
        const typingHTML = `
            <div class="typing-indicator" id="typingIndicator">
                <span>${this.translations[this.language].typing}</span>
                <div class="typing-dots">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        
        messagesContainer.insertAdjacentHTML('beforeend', typingHTML);
        this.scrollToBottom();
        
        // Disable send button
        document.getElementById('chatSendButton').disabled = true;
    }

    hideTyping() {
        this.isTyping = false;
        const typingIndicator = document.getElementById('typingIndicator');
        if (typingIndicator) {
            typingIndicator.remove();
        }
        
        // Re-enable send button
        document.getElementById('chatSendButton').disabled = false;
    }

    scrollToBottom() {
        const messagesContainer = document.getElementById('chatMessages');
        setTimeout(() => {
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }, 50);
    }

    getCurrentTime() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    // Quick actions for common queries
    askAboutMargins() {
        document.getElementById('chatInput').value = "Which products give me the highest profit margins?";
        this.sendMessage();
    }

    askAboutBestSellers() {
        document.getElementById('chatInput').value = "Show me your best selling products";
        this.sendMessage();
    }

    askAboutBudgetProducts() {
        document.getElementById('chatInput').value = "What are some good budget-friendly products under £30?";
        this.sendMessage();
    }
}

// Initialize chatbot when page loads
let chatbot;
document.addEventListener('DOMContentLoaded', function() {
    chatbot = new B2BChatbot();
});

// Global functions for easy access
function openProductChat(sku, name, details) {
    if (window.chatbot) {
        window.chatbot.openProductChat(sku, name, details);
    }
}

function openGeneralChat() {
    if (window.chatbot) {
        window.chatbot.openGeneralChat();
    }
}

// Attach to window for global access
window.chatbot = chatbot;