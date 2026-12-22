// Navigation menu toggle
const navSec = document.getElementById("nav-section");

function handleMenu() {
    navSec.classList.toggle('hidden');
}

// Add scroll effect to navbar
window.addEventListener('scroll', function() {
    const navbar = document.querySelector('nav');
    if (window.scrollY > 50) {
        navbar.classList.add('bg-white');
        navbar.classList.add('shadow-lg');
    } else {
        navbar.classList.remove('shadow-lg');
    }
});

// Smooth scrolling for navigation links
document.addEventListener('DOMContentLoaded', function() {
    // Get all navigation links that point to anchors
    const navLinks = document.querySelectorAll('a[href^="#"]');

    // Add click event listener to each link
    navLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            // Only process links that point to an anchor on the page
            const targetId = this.getAttribute('href');
            if (targetId === '#') return;

            const targetElement = document.querySelector(targetId);
            if (targetElement) {
                e.preventDefault();

                // Close mobile menu if it's open
                if (!navSec.classList.contains('hidden')) {
                    navSec.classList.add('hidden');
                }

                // Smooth scroll to the target element
                targetElement.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
});


const UNAVAILABLE_MESSAGE = 'The recommendation service is temporarily unavailable. Please try again.';
const NO_MATCH_MESSAGE = 'No restaurants in our dataset match your selected locality and cuisine. Try changing your preferences.';
const ERROR_MESSAGE = 'An unexpected error occurred. Please try again.';

function clearResults() {
    for (const id of ['prediction-rating', 'restaurants-list', 'suggestions']) {
        document.getElementById(id).replaceChildren();
    }
    document.getElementById('output').classList.remove('show');
}

function addText(parent, tag, text, className = '') {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = text;
    parent.appendChild(element);
    return element;
}

function displayResults(data) {
    clearResults();
    const output = document.getElementById('output');
    const ratingDiv = document.getElementById('prediction-rating');
    const restaurantsDiv = document.getElementById('restaurants-list');
    const suggestions = document.getElementById('suggestions');
    output.classList.add('show');
    output.dataset.state = data.status;
    if (data.status === 'success') {
        addText(ratingDiv, 'div', `Model-predicted rating: ${data.predicted_rating}`, 'text-xl font-bold');
        // Preserve the existing one-card presentation of the highest stored rating.
        const restaurant = data.restaurants.reduce((best, row) => row.rating > best.rating ? row : best);
        addText(restaurantsDiv, 'h3', `Highest Rated ${data.cuisine} Restaurant in ${data.locality}`, 'text-center text-sm font-bold mb-1');
        const cards = addText(restaurantsDiv, 'div', '', 'grid grid-cols-1 gap-1 mt-1');
        const card = addText(cards, 'div', '', 'bg-gray-800 p-2 rounded-md');
        const nameRating = addText(card, 'div', '', 'flex justify-between items-center');
        addText(nameRating, 'h4', restaurant.name, 'text-sm font-bold text-white');
        addText(nameRating, 'span', `Recorded rating: ★ ${restaurant.rating}`, 'bg-green-600 text-white px-1 py-0.5 rounded text-xs');
        addText(card, 'p', `Locality: ${restaurant.locality.trim()}`, 'text-gray-300 text-xs mt-0.5');
    } else if (data.status === 'no_matches') {
        addText(suggestions, 'p', NO_MATCH_MESSAGE, 'text-center');
    } else if (data.status === 'unavailable') {
        addText(suggestions, 'p', UNAVAILABLE_MESSAGE, 'text-center');
    } else if (data.status === 'cuisine_not_found') {
        addText(suggestions, 'p', 'Choose complete cuisine names listed in our dataset.', 'text-center');
        const locality = typeof data.locality === 'string' ? data.locality.trim() : '';
        addText(suggestions, 'p', locality ? `Available cuisines in ${locality}:` : 'Available cuisines:', 'text-center mt-2');
        const list = addText(suggestions, 'ul', '', 'list-disc pl-5 mt-1');
        // Preserve the original bounded suggestions display within the existing panel.
        for (const cuisine of Array.isArray(data.available_cuisines) ? data.available_cuisines.slice(0, 15) : []) {
            if (typeof cuisine === 'string') addText(list, 'li', cuisine);
        }
    } else if (data.status === 'locality_not_found') {
        addText(suggestions, 'p', 'Choose a locality listed in our dataset.', 'text-center');
    } else {
        addText(suggestions, 'p', data.validationMessage || ERROR_MESSAGE, 'text-center text-red-500');
    }
}

function validSuccess(data) {
    return data.status === 'success' && data.code === 'OK' && data.model_used === true &&
        typeof data.locality === 'string' && typeof data.cuisine === 'string' &&
        Number.isFinite(data.predicted_rating) && data.predicted_rating >= 1 && data.predicted_rating <= 5 &&
        Array.isArray(data.restaurants) && data.restaurants.length > 0 && data.restaurants.every(row =>
            row && typeof row.name === 'string' && row.name.trim() &&
            typeof row.locality === 'string' && typeof row.cuisine === 'string' &&
            Number.isFinite(row.rating) && row.rating >= 0 && row.rating <= 5 &&
            Number.isFinite(row.cost_for_two) && row.cost_for_two >= 0);
}

document.addEventListener('DOMContentLoaded', function () {
    const form = document.getElementById('prediction-form');
    if (!form) return;
    form.addEventListener('invalid', function () {
        displayResults({status: 'error', validationMessage: 'Please enter both locality and cuisine.'});
    }, true);
    form.addEventListener('submit', async function (event) {
        event.preventDefault();
        const button = document.getElementById('predict-btn');
        if (button.disabled) return;
        clearResults();
        const locality = document.getElementById('locality').value.trim();
        const cuisine = document.getElementById('cuisine').value.trim();
        if (!locality || !cuisine) {
            displayResults({status: 'error', validationMessage: 'Please enter both locality and cuisine.'});
            return;
        }
        const spinner = document.getElementById('loading-spinner');
        button.disabled = true;
        spinner.classList.remove('hidden');
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 10000);
        try {
            const response = await fetch('/predict', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({locality, cuisine}), signal: controller.signal
            });
            if (response.status === 503) {
                displayResults({status: 'unavailable'});
                return;
            }
            if (response.status >= 500) throw new Error('server');
            const data = await response.json();
            if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('response');
            if (response.status === 400) {
                if (['locality_not_found', 'cuisine_not_found'].includes(data.status)) displayResults(data);
                else displayResults({status: 'error', validationMessage: 'Please check your locality and cuisine inputs.'});
            } else if (response.ok && validSuccess(data)) {
                displayResults(data);
            } else if (response.ok && data.status === 'no_matches' && data.code === 'NO_MATCHES' &&
                       Array.isArray(data.restaurants) && data.restaurants.length === 0) {
                displayResults(data);
            } else {
                throw new Error('response');
            }
        } catch (error) {
            displayResults({status: error.name === 'AbortError' || error instanceof TypeError ? 'unavailable' : 'error'});
        } finally {
            clearTimeout(timeoutId);
            spinner.classList.add('hidden');
            button.disabled = false; // Existing Predict button retries, with no failure cache.
        }
    });
});

// Optional feedback SDK must never prevent core handler registration above.
let emailReady = false;
try {
    if (window.emailjs && typeof window.emailjs.init === 'function') {
        window.emailjs.init('LBGotSW3D8VaOMttF');
        emailReady = true;
    }
} catch (_) {
    console.warn('Feedback service is unavailable.');
}

// Phone Number Validation
const phoneInput = document.getElementById('phone');

phoneInput.addEventListener('input', function () {
    this.value = this.value.replace(/[^0-9]/g, ''); // Allow only numbers

    if (this.value.length > 10) {
        this.value = this.value.slice(0, 10); // Limit to 10 digits
    }
});

// Add event listener to the contact form
const contactForm = document.getElementById('contact-form');

// Handle contact form submission
if (contactForm) {
    contactForm.addEventListener('submit', function (e) {

        e.preventDefault(); // Prevent default form submission

        // Validate phone number
        const phone = phoneInput.value;
        if (!/^\d{10}$/.test(phone)) {
            alert('Please enter a valid 10-digit phone number.');
            return;
        }

        // Get form data
        const firstName = this.querySelector('input[name="first_name"]').value;
        const lastName = this.querySelector('input[name="last_name"]').value;
        const email = this.querySelector('input[name="email"]').value;
        const feedback = this.querySelector('textarea[name="feedback"]').value;

        // Show loading state
        const submitButton = this.querySelector('button[type="submit"]');
        submitButton.textContent = 'Sending...';
        submitButton.disabled = true;

        // Prepare template parameters with all possible formats to ensure compatibility
        const templateParams = {
            // Format 1: Standard EmailJS format
            from_name: firstName + " " + lastName,
            from_email: email,
            message: feedback + "\n\nPhone: " + phone,

            // Format 2: Original form field names
            first_name: firstName,
            last_name: lastName,
            phone: phone,
            email: email,
            feedback: feedback,

            // Format 3: Alternative naming conventions
            name: firstName + " " + lastName,
            to_name: "Restaurant Owner",

            // Format 4: Additional fields that might be in the template
            subject: "Restaurant Feedback",
            date: new Date().toLocaleDateString()
        };

        // Preserve the existing feedback account and template configuration.
        var serviceID = 'service_0fx4jjj'; // Confirmed correct service ID
        var templateID = 'template_9wm4bcr'; // Confirmed correct template ID




        // No replacement service or fabricated success if the SDK is absent.
        if (!emailReady || !window.emailjs || typeof window.emailjs.send !== 'function') {
            submitButton.textContent = 'Submit Feedback';
            submitButton.disabled = false;
            console.warn('Feedback service is unavailable.');
            return;
        }
        window.emailjs.send(serviceID, templateID, templateParams)
            .then(function() {

                // Change button text to "Feedback Submitted"
                submitButton.textContent = "Feedback Submitted";
                submitButton.classList.add("bg-green-500");
                submitButton.classList.remove("bg-blue-500");

                // Refresh the page after a short delay
                setTimeout(function() {
                    // Refresh the page
                    window.location.reload();
                }, 2000);
            })
            .catch(function() {

                console.warn('Feedback could not be sent.');

                // Reset button text and style
                submitButton.textContent = "Submit Feedback";
                submitButton.classList.remove("bg-green-500");
                submitButton.classList.add("bg-blue-500");
            })
            .finally(function() {
                // Only re-enable the button, don't reset the text (that's handled in the success case)
                submitButton.disabled = false;
            });
    });
}
