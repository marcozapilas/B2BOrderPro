/* Simple Chatbot - Clean, Working JavaScript */

class SimpleChatbot {
    constructor() {
        this.currentLanguage = 'tr';
        this.translations = {
            tr: {
                title: 'B2B Asistan',
                welcome: 'Merhaba! Ben B2B satış asistanınızım. Size nasıl yardımcı olabilirim?',
                placeholder: 'Mesajınızı yazın...',
                selectLanguage: 'Dil seçin:'
            },
            en: {
                title: 'B2B Assistant',
                welcome: 'Hello! I\'m your B2B sales assistant. How can I help you today?',
                placeholder: 'Type your message...',
                selectLanguage: 'Select language:'
            }
        };
        this.init();
    }

    init() {
        this.createChatModal();
        this.createChatButton();
        this.bindEvents();
    }

    createChatButton() {
        const buttonHTML = `
            <button class="simple-chat-btn" onclick="simpleChatbot.openChat()">
                <i class="fas fa-comments"></i>
            </button>
        `;
        document.body.insertAdjacentHTML('beforeend', buttonHTML);
    }

    createChatModal() {
        const modalHTML = `
            <div class="simple-chat-overlay" onclick="simpleChatbot.closeChat()">
                <div class="simple-chat-modal" onclick="event.stopPropagation()">
                    <div class="simple-chat-header">
                        <h4 class="simple-chat-title">${this.translations.tr.title}</h4>
                        <button class="simple-chat-close" onclick="simpleChatbot.closeChat()">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    
                    <div class="simple-lang-selector">
                        <div style="margin-bottom: 10px; font-weight: 500;">${this.translations.tr.selectLanguage}</div>
                        <div class="simple-lang-buttons">
                            <button class="simple-lang-btn active" onclick="simpleChatbot.setLanguage('tr')">
                                🇹🇷 Türkçe
                            </button>
                            <button class="simple-lang-btn" onclick="simpleChatbot.setLanguage('en')">
                                🇬🇧 English
                            </button>
                        </div>
                    </div>
                    
                    <div class="simple-chat-messages" id="simpleChatMessages">
                        <div class="simple-message assistant">
                            <div class="simple-message-bubble">
                                ${this.translations.tr.welcome}
                            </div>
                            <div class="simple-message-time">${this.getCurrentTime()}</div>
                        </div>
                    </div>
                    
                    <div class="simple-chat-input-area">
                        <textarea class="simple-chat-input" 
                                  id="simpleChatInput"
                                  placeholder="${this.translations.tr.placeholder}" 
                                  rows="1"></textarea>
                        <button class="simple-chat-send" onclick="simpleChatbot.sendMessage()">
                            <i class="fas fa-paper-plane"></i>
                        </button>
                    </div>
                </div>
            </div>
        `;
        document.body.insertAdjacentHTML('beforeend', modalHTML);
    }

    openChat() {
        document.querySelector('.simple-chat-overlay').style.display = 'block';
        document.querySelector('.simple-chat-input').focus();
    }

    closeChat() {
        document.querySelector('.simple-chat-overlay').style.display = 'none';
    }

    setLanguage(lang) {
        this.currentLanguage = lang;
        
        // Update active button
        document.querySelectorAll('.simple-lang-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        event.target.classList.add('active');
        
        // Update UI text
        document.querySelector('.simple-chat-title').textContent = this.translations[lang].title;
        document.querySelector('.simple-chat-input').placeholder = this.translations[lang].placeholder;
        
        // Update welcome message
        document.querySelector('.simple-message.assistant .simple-message-bubble').textContent = 
            this.translations[lang].welcome;
    }

    sendMessage() {
        const input = document.getElementById('simpleChatInput');
        const message = input.value.trim();
        
        if (!message) return;
        
        // Add user message
        this.addMessage(message, 'user');
        input.value = '';
        
        // Show typing indicator
        this.showTyping();
        
        // Send to backend
        fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: message,
                language: this.currentLanguage
            })
        })
        .then(response => response.json())
        .then(data => {
            this.hideTyping();
            if (data.success) {
                this.addMessage(data.response, 'assistant');
            } else {
                const errorMsg = this.currentLanguage === 'tr' ? 
                    'Üzgünüm, şu anda yanıt veremiyorum. Lütfen daha sonra tekrar deneyin.' :
                    'Sorry, I cannot respond right now. Please try again later.';
                this.addMessage(errorMsg, 'assistant');
            }
        })
        .catch(error => {
            this.hideTyping();
            console.error('Chat error:', error);
            const errorMsg = this.currentLanguage === 'tr' ? 
                'Bağlantı hatası. Lütfen daha sonra tekrar deneyin.' :
                'Connection error. Please try again later.';
            this.addMessage(errorMsg, 'assistant');
        });
    }

    addMessage(text, sender) {
        const messagesContainer = document.getElementById('simpleChatMessages');
        const messageHTML = `
            <div class="simple-message ${sender}">
                <div class="simple-message-bubble">
                    ${text}
                </div>
                <div class="simple-message-time">${this.getCurrentTime()}</div>
            </div>
        `;
        messagesContainer.insertAdjacentHTML('beforeend', messageHTML);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    showTyping() {
        const messagesContainer = document.getElementById('simpleChatMessages');
        const typingHTML = `
            <div class="simple-message assistant typing-indicator">
                <div class="simple-message-bubble">
                    <i class="fas fa-circle"></i>
                    <i class="fas fa-circle"></i>
                    <i class="fas fa-circle"></i>
                </div>
            </div>
        `;
        messagesContainer.insertAdjacentHTML('beforeend', typingHTML);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    hideTyping() {
        const typingIndicator = document.querySelector('.typing-indicator');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }

    getCurrentTime() {
        return new Date().toLocaleTimeString('tr-TR', { 
            hour: '2-digit', 
            minute: '2-digit' 
        });
    }

    bindEvents() {
        // Enter key to send message
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                const activeInput = document.querySelector('.simple-chat-input:focus');
                if (activeInput) {
                    e.preventDefault();
                    this.sendMessage();
                }
            }
        });
        
        // Auto-resize textarea
        document.addEventListener('input', (e) => {
            if (e.target.classList.contains('simple-chat-input')) {
                e.target.style.height = 'auto';
                e.target.style.height = Math.min(e.target.scrollHeight, 100) + 'px';
            }
        });
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.simpleChatbot = new SimpleChatbot();
});

// Fallback global functions
function openSimpleChat() {
    if (window.simpleChatbot) {
        window.simpleChatbot.openChat();
    }
}