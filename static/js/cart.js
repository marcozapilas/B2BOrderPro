// Homend B2B Catalog - Cart Management JavaScript

class CartManager {
    constructor() {
        this.init();
    }

    init() {
        this.bindEvents();
        this.updateCartBadge();
        this.initQuantityInputs();
    }

    bindEvents() {
        // Add to cart form submissions
        document.addEventListener('submit', (e) => {
            if (e.target.matches('form[action*="add_to_cart"]')) {
                this.handleAddToCart(e);
            }
        });

        // Cart update buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('.cart-update-btn') || e.target.closest('.cart-update-btn')) {
                this.handleCartUpdate(e);
            }
        });

        // Quantity input changes
        document.addEventListener('change', (e) => {
            if (e.target.matches('input[name="quantity"]')) {
                this.validateQuantity(e.target);
            }
        });

        // Checkout form validation
        const checkoutForm = document.getElementById('checkout-form');
        if (checkoutForm) {
            checkoutForm.addEventListener('submit', (e) => {
                this.validateCheckoutForm(e);
            });
        }
    }

    handleAddToCart(e) {
        const form = e.target;
        const quantityInput = form.querySelector('input[name="quantity"]');
        const submitBtn = form.querySelector('button[type="submit"]');
        
        // Validate quantity
        if (!this.validateQuantity(quantityInput)) {
            e.preventDefault();
            return;
        }

        // Show loading state
        if (submitBtn) {
            const originalText = submitBtn.innerHTML;
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Adding...';
            submitBtn.disabled = true;
            
            // Restore button after a delay (in case of redirect failure)
            setTimeout(() => {
                submitBtn.innerHTML = originalText;
                submitBtn.disabled = false;
            }, 3000);
        }

        // Update cart badge after a short delay
        setTimeout(() => {
            this.updateCartBadge();
        }, 500);
    }

    handleCartUpdate(e) {
        const button = e.target.closest('form').querySelector('button[type="submit"]');
        if (button) {
            const originalContent = button.innerHTML;
            button.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
            button.disabled = true;
            
            // Restore button after delay
            setTimeout(() => {
                button.innerHTML = originalContent;
                button.disabled = false;
            }, 2000);
        }
    }

    validateQuantity(input) {
        if (!input) return true;
        
        const value = parseInt(input.value);
        const min = parseInt(input.getAttribute('min')) || 1;
        const max = parseInt(input.getAttribute('max')) || 999;
        
        if (isNaN(value) || value < min || value > max) {
            input.classList.add('is-invalid');
            this.showValidationMessage(input, `Quantity must be between ${min} and ${max}`);
            return false;
        }
        
        input.classList.remove('is-invalid');
        this.hideValidationMessage(input);
        return true;
    }

    showValidationMessage(input, message) {
        let feedback = input.parentNode.querySelector('.invalid-feedback');
        if (!feedback) {
            feedback = document.createElement('div');
            feedback.className = 'invalid-feedback';
            input.parentNode.appendChild(feedback);
        }
        feedback.textContent = message;
    }

    hideValidationMessage(input) {
        const feedback = input.parentNode.querySelector('.invalid-feedback');
        if (feedback) {
            feedback.remove();
        }
    }

    validateCheckoutForm(e) {
        const form = e.target;
        const requiredFields = form.querySelectorAll('input[required]');
        let isValid = true;
        
        requiredFields.forEach(field => {
            if (!field.value.trim()) {
                field.classList.add('is-invalid');
                this.showValidationMessage(field, `${this.getFieldLabel(field)} is required`);
                isValid = false;
            } else {
                field.classList.remove('is-invalid');
                this.hideValidationMessage(field);
                
                // Additional email validation
                if (field.type === 'email' && !this.validateEmail(field.value)) {
                    field.classList.add('is-invalid');
                    this.showValidationMessage(field, 'Please enter a valid email address');
                    isValid = false;
                }
            }
        });
        
        if (!isValid) {
            e.preventDefault();
            this.showAlert('Please fill in all required fields correctly.', 'danger');
            
            // Focus on first invalid field
            const firstInvalid = form.querySelector('.is-invalid');
            if (firstInvalid) {
                firstInvalid.focus();
            }
        } else {
            // Show loading state for submit button
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Submitting Order...';
                submitBtn.disabled = true;
            }
        }
    }

    getFieldLabel(field) {
        const label = document.querySelector(`label[for="${field.id}"]`);
        return label ? label.textContent.replace('*', '').trim() : field.name;
    }

    validateEmail(email) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return emailRegex.test(email);
    }

    updateCartBadge() {
        fetch('/cart_count')
            .then(response => response.json())
            .then(data => {
                const badge = document.getElementById('cart-badge');
                if (badge) {
                    badge.textContent = data.count;
                    
                    // Add animation for visual feedback
                    badge.classList.add('pulse');
                    setTimeout(() => {
                        badge.classList.remove('pulse');
                    }, 500);
                }
            })
            .catch(error => {
                console.log('Error updating cart count:', error);
            });
    }

    showAlert(message, type = 'info') {
        // Remove existing alerts
        const existingAlerts = document.querySelectorAll('.alert.dynamic-alert');
        existingAlerts.forEach(alert => alert.remove());
        
        // Create new alert
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show dynamic-alert`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        // Insert after navbar
        const navbar = document.querySelector('.navbar');
        if (navbar) {
            navbar.insertAdjacentElement('afterend', alertDiv);
        }
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 5000);
    }

    initQuantityInputs() {
        // Add increment/decrement functionality to quantity inputs
        document.querySelectorAll('input[name="quantity"]').forEach(input => {
            this.addQuantityControls(input);
        });
    }

    addQuantityControls(input) {
        if (input.dataset.controlsAdded) return;
        
        const wrapper = document.createElement('div');
        wrapper.className = 'input-group';
        
        const decrementBtn = document.createElement('button');
        decrementBtn.className = 'btn btn-outline-secondary';
        decrementBtn.type = 'button';
        decrementBtn.innerHTML = '<i class="fas fa-minus"></i>';
        
        const incrementBtn = document.createElement('button');
        incrementBtn.className = 'btn btn-outline-secondary';
        incrementBtn.type = 'button';
        incrementBtn.innerHTML = '<i class="fas fa-plus"></i>';
        
        // Wrap input and add buttons
        input.parentNode.insertBefore(wrapper, input);
        wrapper.appendChild(decrementBtn);
        wrapper.appendChild(input);
        wrapper.appendChild(incrementBtn);
        
        // Add event listeners
        decrementBtn.addEventListener('click', () => {
            const currentValue = parseInt(input.value) || 1;
            const minValue = parseInt(input.getAttribute('min')) || 1;
            if (currentValue > minValue) {
                input.value = currentValue - 1;
                this.validateQuantity(input);
            }
        });
        
        incrementBtn.addEventListener('click', () => {
            const currentValue = parseInt(input.value) || 1;
            const maxValue = parseInt(input.getAttribute('max')) || 999;
            if (currentValue < maxValue) {
                input.value = currentValue + 1;
                this.validateQuantity(input);
            }
        });
        
        input.dataset.controlsAdded = 'true';
    }
}

// Utility functions
const Utils = {
    formatCurrency: (amount) => {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: 'USD'
        }).format(amount);
    },
    
    debounce: (func, wait) => {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    throttle: (func, limit) => {
        let inThrottle;
        return function() {
            const args = arguments;
            const context = this;
            if (!inThrottle) {
                func.apply(context, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    }
};

// Add pulse animation CSS
const style = document.createElement('style');
style.textContent = `
    .pulse {
        animation: pulse 0.5s ease-in-out;
    }
    
    @keyframes pulse {
        0% { transform: scale(1); }
        50% { transform: scale(1.1); }
        100% { transform: scale(1); }
    }
    
    .loading-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.5);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 9999;
    }
    
    .loading-spinner {
        background: white;
        padding: 2rem;
        border-radius: 0.5rem;
        text-align: center;
    }
`;
document.head.appendChild(style);

// Initialize cart manager when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new CartManager();
    
    // Add smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
    
    // Add loading states to forms
    document.querySelectorAll('form').forEach(form => {
        form.addEventListener('submit', function() {
            const submitBtn = this.querySelector('button[type="submit"]');
            if (submitBtn && !submitBtn.disabled) {
                setTimeout(() => {
                    const spinner = document.createElement('i');
                    spinner.className = 'fas fa-spinner fa-spin me-2';
                    submitBtn.insertBefore(spinner, submitBtn.firstChild);
                    submitBtn.disabled = true;
                }, 100);
            }
        });
    });
});

// Add error handling for image loading
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('img').forEach(img => {
        img.addEventListener('error', function() {
            this.src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjIwMCIgdmlld0JveD0iMCAwIDIwMCAyMDAiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxyZWN0IHdpZHRoPSIyMDAiIGhlaWdodD0iMjAwIiBmaWxsPSIjRjhGOUZBIi8+CjxwYXRoIGQ9Ik0xMDAgNzBDMTA1LjUyMyA3MCAxMTAgNzQuNDc3IDExMCA4MFY5MEMxMTAgOTUuNTIzIDEwNS41MjMgMTAwIDEwMCAxMDBDOTQuNDc3IDEwMCA5MCA5NS41MjMgOTAgOTBWODBDOTAgNzQuNDc3IDk0LjQ3NyA3MCAxMDAgNzBaIiBmaWxsPSIjOUM5Qzk4Ii8+CjxwYXRoIGQ9Ik04MCA2MEMONS41MjMgNjAgOTAgNjQuNDc3IDkwIDcwSDExMEMxMTAgNjQuNDc3IDExNC40NzcgNjAgMTIwIDYwSDE0MEMxNTAuNDU3IDYwIDE2MCA2OS41NDMgMTYwIDgwVjEyMEMxNjAgMTMwLjQ1NyAxNTAuNDU3IDE0MCAxNDAgMTQwSDYwQzQ5LjU0MyAxNDAgNDAgMTMwLjQ1NyA0MCAxMjBWODBDNDAgNjkuNTQzIDQ5LjU0MyA2MCA2MCA2MEg4MFoiIHN0cm9rZT0iIzlDOUM5OCIgc3Ryb2tlLXdpZHRoPSI0IiBmaWxsPSJub25lIi8+Cjx0ZXh0IHg9IjEwMCIgeT0iMTcwIiB0ZXh0LWFuY2hvcj0ibWlkZGxlIiBmb250LWZhbWlseT0iQXJpYWwiIGZvbnQtc2l6ZT0iMTIiIGZpbGw9IiM5QzlDOTgiPk5vIEltYWdlPC90ZXh0Pgo8L3N2Zz4K';
            this.alt = 'Product image not available';
        });
    });
});
