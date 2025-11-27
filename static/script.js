// ZAKI Faucet JavaScript

// Mobile Navigation Toggle
document.addEventListener('DOMContentLoaded', function() {
    const navToggle = document.getElementById('navToggle');
    const mobileMenu = document.getElementById('mobileMenu');
    
    if (navToggle && mobileMenu) {
        navToggle.addEventListener('click', function() {
            mobileMenu.classList.toggle('active');
            navToggle.classList.toggle('active');
        });
        
        // Close mobile menu when clicking outside
        document.addEventListener('click', function(e) {
            if (!navToggle.contains(e.target) && !mobileMenu.contains(e.target)) {
                mobileMenu.classList.remove('active');
                navToggle.classList.remove('active');
            }
        });
    }
    
    // Auto-hide flash messages after 5 seconds
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(function(msg) {
        setTimeout(function() {
            msg.style.opacity = '0';
            msg.style.transform = 'translateX(50px)';
            setTimeout(function() {
                msg.remove();
            }, 300);
        }, 5000);
    });
    
    // Focus captcha input if exists
    const captchaInput = document.querySelector('.captcha-input');
    if (captchaInput) {
        // Don't auto-focus on mobile
        if (window.innerWidth > 768) {
            captchaInput.focus();
        }
    }
});

// Password Toggle Function
function togglePassword(inputId) {
    const input = document.getElementById(inputId);
    const button = input.parentElement.querySelector('.password-toggle i');
    
    if (input.type === 'password') {
        input.type = 'text';
        button.classList.remove('fa-eye');
        button.classList.add('fa-eye-slash');
    } else {
        input.type = 'password';
        button.classList.remove('fa-eye-slash');
        button.classList.add('fa-eye');
    }
}

// Refresh Captcha
async function refreshCaptcha() {
    const refreshBtn = document.querySelector('.captcha-refresh');
    const captchaQuestion = document.getElementById('captchaQuestion');
    const captchaInput = document.querySelector('.captcha-input');
    
    if (refreshBtn) {
        // Add spinning animation
        refreshBtn.querySelector('i').classList.add('fa-spin');
    }
    
    try {
        const response = await fetch('/api/refresh-captcha');
        if (response.ok) {
            const data = await response.json();
            if (captchaQuestion) {
                captchaQuestion.textContent = data.question;
            }
            if (captchaInput) {
                captchaInput.value = '';
                captchaInput.focus();
            }
        }
    } catch (error) {
        console.error('Failed to refresh captcha:', error);
    } finally {
        if (refreshBtn) {
            refreshBtn.querySelector('i').classList.remove('fa-spin');
        }
    }
}

// Format large numbers with commas
function formatNumber(num) {
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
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

// Add loading state to forms
document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', function(e) {
        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn && !submitBtn.disabled) {
            submitBtn.disabled = true;
            const originalHTML = submitBtn.innerHTML;
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> <span>Processing...</span>';
            
            // Store original for potential restore
            submitBtn.dataset.originalHtml = originalHTML;
            
            // Re-enable after 15 seconds as fallback
            setTimeout(() => {
                if (submitBtn.disabled) {
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = originalHTML;
                }
            }, 15000);
        }
    });
});

// Navbar scroll effect
window.addEventListener('scroll', function() {
    const navbar = document.querySelector('.navbar');
    if (navbar) {
        if (window.scrollY > 50) {
            navbar.style.background = 'rgba(15, 20, 25, 0.95)';
            navbar.style.boxShadow = '0 4px 20px rgba(0, 0, 0, 0.3)';
        } else {
            navbar.style.background = 'rgba(15, 20, 25, 0.85)';
            navbar.style.boxShadow = 'none';
        }
    }
});

// Animate elements on scroll
const observerOptions = {
    root: null,
    rootMargin: '0px',
    threshold: 0.1
};

const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.style.opacity = '1';
            entry.target.style.transform = 'translateY(0)';
        }
    });
}, observerOptions);

// Observe cards and sections for scroll animations
document.querySelectorAll('.stat-card, .currency-card, .feature-card, .dash-card').forEach(el => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(20px)';
    el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
    observer.observe(el);
});

// Format time as mm:ss
function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

// Copy to clipboard utility
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showToast('Copied to clipboard!', 'success');
    }).catch(err => {
        console.error('Failed to copy:', err);
    });
}

// Toast notification
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `flash-message flash-${type}`;
    toast.innerHTML = `
        <i class="fas ${type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : 'fa-info-circle'}"></i>
        <span>${message}</span>
        <button class="flash-close" onclick="this.parentElement.remove()">
            <i class="fas fa-times"></i>
        </button>
    `;
    
    let container = document.querySelector('.flash-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'flash-container';
        document.body.appendChild(container);
    }
    
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(50px)';
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

// Parallax effect for orbs (subtle)
document.addEventListener('mousemove', function(e) {
    const orbs = document.querySelectorAll('.orb');
    if (orbs.length === 0) return;
    
    const x = e.clientX / window.innerWidth;
    const y = e.clientY / window.innerHeight;
    
    orbs.forEach((orb, index) => {
        const speed = (index + 1) * 10;
        const xOffset = (x - 0.5) * speed;
        const yOffset = (y - 0.5) * speed;
        orb.style.transform = `translate(${xOffset}px, ${yOffset}px)`;
    });
});

// Check cooldown status via API
async function checkCooldown(currency) {
    try {
        const response = await fetch(`/api/check-cooldown/${currency}`);
        if (response.ok) {
            const data = await response.json();
            return data;
        }
    } catch (error) {
        console.error('Failed to check cooldown:', error);
    }
    return { can_claim: false, cooldown_remaining: 0 };
}

// Fetch recent claims
async function fetchRecentClaims(currency) {
    try {
        const response = await fetch(`/api/recent-claims/${currency}`);
        if (response.ok) {
            const data = await response.json();
            return data.claims;
        }
    } catch (error) {
        console.error('Failed to fetch claims:', error);
    }
    return [];
}

// Get balance
async function getBalance(currency) {
    try {
        const response = await fetch(`/api/get-balance/${currency}`);
        if (response.ok) {
            const data = await response.json();
            return data;
        }
    } catch (error) {
        console.error('Failed to get balance:', error);
    }
    return { tokens: 0, crypto: 0, can_withdraw: false };
}

// Keyboard shortcuts
document.addEventListener('keydown', function(e) {
    // Press 'Enter' to submit claim form when captcha is focused
    if (e.key === 'Enter' && document.activeElement.classList.contains('captcha-input')) {
        const form = document.activeElement.closest('form');
        if (form) {
            form.submit();
        }
    }
});

// Currency tab keyboard navigation
const currencyTabs = document.querySelectorAll('.currency-tab, .faucet-tab');
currencyTabs.forEach((tab, index) => {
    tab.setAttribute('tabindex', '0');
    tab.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            this.click();
        }
    });
});

// Claim option selection with keyboard
const claimOptions = document.querySelectorAll('.claim-option');
claimOptions.forEach(option => {
    option.setAttribute('tabindex', '0');
    option.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            const input = this.querySelector('input[type="radio"]');
            if (input) {
                input.checked = true;
                input.dispatchEvent(new Event('change'));
            }
        }
    });
});

console.log('🚀 ZAKI Faucet v2.0 loaded successfully!');
console.log('💰 Token System: 1 token = 0.5 satoshi');
console.log('🔒 Bot Protection: Math CAPTCHA enabled');
