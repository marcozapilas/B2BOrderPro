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
        this.responseFormat = 'text'; // Default response format: text, markdown, json
        this.isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent);
        this.isIPhone16 = this.isIOS && window.screen.height >= 852; // iPhone 16 series detection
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
                    
                    <div class="chat-content">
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
            </div>
        `;
        
        document.body.insertAdjacentHTML('beforeend', modalHTML);
    }

    createGeneralChatButton() {
        console.log('Creating general chat button...');
        const buttonHTML = `
            <button class="general-chat-button" onclick="openGeneralChat()" title="Chat with B2B Assistant">
                <i class="fas fa-comments"></i>
            </button>
        `;
        
        document.body.insertAdjacentHTML('beforeend', buttonHTML);
        console.log('General chat button created');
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

        // iOS specific input handling - prevent keyboard from hiding input
        if (this.isIOS) {
            const chatInput = document.getElementById('chatInput');
            const chatModal = document.getElementById('chatModal');
            
            // Keep input visible on iOS
            chatInput.addEventListener('focus', () => {
                setTimeout(() => {
                    chatInput.scrollIntoView({ 
                        behavior: 'smooth', 
                        block: 'center',
                        inline: 'nearest' 
                    });
                }, 300); // Delay for keyboard animation
            });
            
            // Prevent input container from disappearing
            chatInput.addEventListener('blur', () => {
                // Force input to stay visible even after blur
                setTimeout(() => {
                    const inputContainer = document.querySelector('.chat-input-container');
                    if (inputContainer) {
                        inputContainer.style.visibility = 'visible';
                        inputContainer.style.opacity = '1';
                        inputContainer.style.transform = 'translateY(0)';
                    }
                }, 100);
            });
            
            // Handle viewport changes on iOS
            window.addEventListener('resize', () => {
                const inputContainer = document.querySelector('.chat-input-container');
                if (inputContainer && this.isOpen) {
                    inputContainer.style.position = 'fixed';
                    inputContainer.style.bottom = '0';
                    inputContainer.style.zIndex = '1001';
                }
            });
        }

        // Close chat on overlay click
        document.getElementById('chatOverlay').addEventListener('click', (e) => {
            if (e.target.id === 'chatOverlay') {
                this.closeChat();
            }
        });
    }



    openGeneralChat() {
        this.currentProductSku = null;
        
        // Update chat title
        document.getElementById('chatTitle').innerHTML = 
            `<i class="fas fa-robot me-2"></i>B2B Assistant`;
        
        // No product context needed for general chat
        
        this.openChat();
    }

    openChat() {
        this.isOpen = true;
        document.getElementById('chatOverlay').style.display = 'block';
        document.getElementById('chatModal').style.display = 'block';
        
        // iOS specific viewport handling
        if (this.isIOS) {
            // Prevent viewport zoom on input focus
            const viewport = document.querySelector('meta[name=viewport]');
            const originalContent = viewport.content;
            viewport.content = 'width=device-width, initial-scale=1.0, user-scalable=no, viewport-fit=cover';
            
            // Force input container to stay at bottom and always visible
            const inputContainer = document.querySelector('.chat-input-container');
            if (inputContainer) {
                inputContainer.style.position = 'fixed';
                inputContainer.style.bottom = '0';
                inputContainer.style.left = '0';
                inputContainer.style.right = '0';
                inputContainer.style.width = '100%';
                inputContainer.style.zIndex = '9999';
                inputContainer.style.backgroundColor = 'rgba(255, 255, 255, 0.98)';
                inputContainer.style.backdropFilter = 'blur(15px)';
                inputContainer.style.transform = 'none';
                inputContainer.style.visibility = 'visible';
                inputContainer.style.opacity = '1';
                inputContainer.style.display = 'block';
            }
            
            // Store original for cleanup
            this.originalViewport = originalContent;
        }
        
        // Focus on input
        setTimeout(() => {
            const chatInput = document.getElementById('chatInput');
            if (chatInput) {
                chatInput.focus();
                // For iOS, ensure input stays visible
                if (this.isIOS) {
                    chatInput.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                }
            }
        }, 100);
        
        // Scroll to bottom
        this.scrollToBottom();
    }

    closeChat() {
        this.isOpen = false;
        document.getElementById('chatOverlay').style.display = 'none';
        document.getElementById('chatModal').style.display = 'none';
        
        // Cleanup iOS viewport changes
        if (this.isIOS && this.originalViewport) {
            const viewport = document.querySelector('meta[name=viewport]');
            viewport.content = this.originalViewport;
            this.originalViewport = null;
        }
    }

    async sendMessage() {
        const input = document.getElementById('chatInput');
        const message = input.value.trim();
        
        if (!message || this.isTyping) return;
        
        // Add user message
        this.addMessage('user', message);
        input.value = '';
        input.style.height = 'auto';
        
        // iOS: Force input container to stay visible after sending message
        if (this.isIOS) {
            const inputContainer = document.querySelector('.chat-input-container');
            if (inputContainer) {
                inputContainer.style.position = 'fixed';
                inputContainer.style.bottom = '0';
                inputContainer.style.zIndex = '9999';
                inputContainer.style.visibility = 'visible';
                inputContainer.style.opacity = '1';
                inputContainer.style.transform = 'none';
            }
        }
        
        // Show typing indicator
        this.showTyping();
        
        try {
            // Generate or get session ID for conversation history
            let sessionId = sessionStorage.getItem('chatbot_session_id');
            if (!sessionId) {
                sessionId = 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
                sessionStorage.setItem('chatbot_session_id', sessionId);
            }
            
            // Prepare enhanced request with conversation history support
            const requestBody = {
                message: message,
                language: this.language,
                session_id: sessionId,
                response_format: this.responseFormat || 'text'
            };
            
            // Add product context if available
            if (this.currentProductSku) {
                requestBody.sku = this.currentProductSku;
            }
            
            // Add user ID if logged in (check for user info in page)
            const userInfo = this.getUserInfo();
            if (userInfo) {
                requestBody.user_id = userInfo.user_id;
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
        }, 100);
        // Force scroll after a short delay to ensure DOM is updated
        setTimeout(() => {
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }, 300);
    }

    getCurrentTime() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    // Get user information for personalization
    getUserInfo() {
        try {
            // Try to get user info from page metadata or global variables
            if (window.currentUser) {
                return {
                    user_id: window.currentUser.id,
                    name: window.currentUser.name,
                    company: window.currentUser.company
                };
            }
            
            // Try to get from session data in page
            const userDataElement = document.querySelector('[data-user-id]');
            if (userDataElement) {
                return {
                    user_id: userDataElement.getAttribute('data-user-id'),
                    name: userDataElement.getAttribute('data-user-name'),
                    company: userDataElement.getAttribute('data-user-company')
                };
            }
            
            // Check if user is logged in from navigation
            const userNav = document.querySelector('.navbar-nav .dropdown-toggle');
            if (userNav && userNav.textContent.trim() !== 'Giriş Yap') {
                // User is logged in, extract info from navigation
                return {
                    user_id: sessionStorage.getItem('user_id'),
                    name: userNav.textContent.trim()
                };
            }
            
            return null;
        } catch (e) {
            console.log('Could not get user info:', e);
            return null;
        }
    }
    
    // Set response format preference
    setResponseFormat(format) {
        this.responseFormat = format;
        localStorage.setItem('chatbot_response_format', format);
    }
    
    // Load response format preference
    loadResponseFormat() {
        const saved = localStorage.getItem('chatbot_response_format');
        if (saved) {
            this.responseFormat = saved;
        }
    }
    
    // Clear conversation history
    clearConversationHistory() {
        sessionStorage.removeItem('chatbot_session_id');
        this.messages = [];
        const messagesContainer = document.getElementById('chatMessages');
        if (messagesContainer) {
            messagesContainer.innerHTML = '';
            // Add welcome message back
            this.addMessage('assistant', this.translations[this.language].welcome);
        }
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
    window.chatbot = chatbot; // Attach to window for global access
});

// Global functions for easy access
function openGeneralChat() {
    if (window.chatbot) {
        window.chatbot.openGeneralChat();
    }
}