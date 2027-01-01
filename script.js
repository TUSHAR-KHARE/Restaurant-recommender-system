// Same-origin canonical API. Dataset strings are rendered only with textContent.
const navSec = document.getElementById('nav-section');
const navigation = document.querySelector('nav');
const navigationToggles = document.querySelectorAll('[aria-controls="nav-section"]');
function handleMenu() {
    const open = navSec.classList.contains('hidden');
    navSec.classList.toggle('hidden', !open);
    navigationToggles.forEach(b => b.setAttribute('aria-expanded', String(open)));
    if (open) navSec.querySelector('button').focus();
}
document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !navSec.classList.contains('hidden')) {
        handleMenu();
        navigation.querySelector(':scope > button').focus();
    }
});
document.querySelectorAll('a[href^="#"]').forEach(link => link.addEventListener('click', () => {
    navSec.classList.add('hidden');
    navigationToggles.forEach(b => b.setAttribute('aria-expanded', 'false'));
}));

// The last section above the fixed navbar is the current section, including near
// the page bottom where a tall section may never intersect a narrow viewport band.
const sectionLinks = [...document.querySelectorAll('nav a[href^="#"]')];
const sections = [...document.querySelectorAll('main > section[id]')];
function updateActiveSection() {
    const boundary = navigation.offsetHeight + 24;
    const atPageEnd = Math.ceil(window.scrollY + window.innerHeight) >= document.documentElement.scrollHeight - 2;
    const current = atPageEnd ? sections.at(-1) : sections.filter(section => section.getBoundingClientRect().top <= boundary).at(-1) || sections[0];
    sectionLinks.forEach(link => {
        if (link.hash === '#' + current.id) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
    });
}
window.addEventListener('scroll', updateActiveSection, {passive:true});
window.addEventListener('resize', updateActiveSection);
updateActiveSection();

function addText(parent, tag, text, className = '') {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = text;
    parent.appendChild(element);
    return element;
}

// Editable ARIA combobox: search filters option labels only; submitted values must
// be selected exact catalog values, never the user's arbitrary search substring.
class SearchSelect {
    constructor(id, onChange) {
        this.input = document.getElementById(id);
        this.list = document.getElementById(id + '-options');
        this.items = []; this.filtered = []; this.value = null; this.active = -1;
        this.onChange = onChange;
        this.input.addEventListener('focus', () => this.show());
        this.input.addEventListener('click', () => { if (this.list.hidden) this.show(); });
        this.input.addEventListener('input', () => {
            this.value = null; this.input.removeAttribute('aria-invalid');
            this.onChange(); this.show();
        });
        this.input.addEventListener('keydown', e => {
            if (['ArrowDown','ArrowUp','Enter','Escape'].includes(e.key)) {
                if (e.key === 'Enter' && this.list.hidden) return;
                e.preventDefault();
                if (e.key === 'Escape') { this.close(); return; }
                if (e.key === 'Enter') { if (this.active >= 0) this.choose(this.filtered[this.active]); return; }
                if (this.list.hidden) this.show();
                this.active = Math.max(0, Math.min(this.filtered.length - 1, this.active + (e.key === 'ArrowDown' ? 1 : -1)));
                this.highlight();
            }
        });
        this.input.addEventListener('blur', () => this.close());
        this.list.addEventListener('pointerdown', e => {
            const option = e.target.closest('[role=option]');
            if (option) { e.preventDefault(); this.choose(this.filtered[Number(option.dataset.index)]); }
        });
    }
    setItems(items) {
        this.items = items; this.value = null; this.input.value = ''; this.close();
        this.input.disabled = false;
    }
    clear(disabled = false) {
        this.value = null; this.items = []; this.input.value = ''; this.input.disabled = disabled; this.close();
    }
    show() {
        if (this.input.disabled) return;
        const query = this.value ? '' : this.input.value.trim().toLocaleLowerCase();
        this.filtered = this.items.filter(x => x.label.toLocaleLowerCase().includes(query));
        this.list.replaceChildren(); this.active = -1;
        this.filtered.forEach((item, i) => {
            const li = addText(this.list, 'li', item.label);
            li.id = this.input.id + '-option-' + i; li.setAttribute('role', 'option');
            li.setAttribute('aria-selected', 'false'); li.dataset.index = String(i);
        });
        if (!this.filtered.length) addText(this.list, 'li', 'No matching options', 'empty-option');
        this.list.hidden = false; this.input.setAttribute('aria-expanded', 'true');
        this.input.removeAttribute('aria-activedescendant');
    }
    highlight() {
        const options = [...this.list.querySelectorAll('[role=option]')];
        options.forEach((li, i) => li.setAttribute('aria-selected', String(i === this.active)));
        const li = options[this.active];
        if (li) { this.input.setAttribute('aria-activedescendant', li.id); li.scrollIntoView({block:'nearest'}); }
    }
    choose(item) {
        if (!item) return;
        this.value = item.value; this.input.value = item.label;
        this.input.removeAttribute('aria-invalid'); this.close(); this.onChange();
    }
    close() {
        this.list.hidden = true; this.input.setAttribute('aria-expanded', 'false');
        this.input.removeAttribute('aria-activedescendant');
    }
}

const form = document.getElementById('recommendation-form');
const button = document.getElementById('recommend-btn');
const statusLine = document.getElementById('recommendation-status');
const results = document.getElementById('results');
const cards = document.getElementById('restaurant-cards');
const retry = document.getElementById('retry-options');
const minimum = document.getElementById('min-rating');
let requestVersion = 0, requestController = null, optionsVersion = 0, optionsController = null, busy = false;
function message(text, state = 'initial') { statusLine.textContent = text; statusLine.dataset.state = state; }
function setBusy(value) {
    busy = value; form.setAttribute('aria-busy', String(value)); button.disabled = value || locality.input.disabled;
    button.textContent = value ? 'Finding restaurants…' : 'Recommend Restaurants';
}
function invalidate() {
    requestVersion++; requestController?.abort(); requestController = null;
    results.hidden = true; cards.replaceChildren(); setBusy(false);
    message('');
}
const cuisine = new SearchSelect('cuisine', invalidate);
const locality = new SearchSelect('locality', () => {
    invalidate(); cuisine.clear(true);
    cuisine.input.placeholder = 'Choose a locality first';
    loadOptions(locality.value);
});
minimum.addEventListener('change', invalidate);

function validOptions(data) {
    return data && data.status === 'success' && data.code === 'OK' && data.data_version === 'restaurants_v1' &&
        Array.isArray(data.localities) && data.localities.length > 0 && data.localities.every(x => typeof x === 'string' && x.trim()) &&
        new Set(data.localities).size === data.localities.length && Array.isArray(data.cuisines) &&
        data.cuisines.every(x => x && typeof x.value === 'string' && x.value.trim() && typeof x.label === 'string' && x.label.trim()) &&
        new Set(data.cuisines.map(x => x.value)).size === data.cuisines.length;
}
async function loadOptions(selected = null, initial = false) {
    const version = ++optionsVersion; optionsController?.abort();
    if (!initial && !selected) { retry.hidden = true; return; }
    const controller = new AbortController(); optionsController = controller;
    const timer = setTimeout(() => controller.abort(), 10000);
    retry.hidden = true;
    message(initial ? 'Loading locality and cuisine options…' : 'Loading cuisines for your locality…', 'loading');
    try {
        const response = await fetch('/recommendation-options' + (selected ? '?locality=' + encodeURIComponent(selected) : ''), {signal:controller.signal});
        if (!response.ok) throw new Error('options');
        const data = await response.json();
        if (version !== optionsVersion) return;
        if (!validOptions(data) || data.locality !== selected) throw new Error('options');
        if (initial) locality.setItems(data.localities.map(x => ({value:x,label:x})));
        else { cuisine.setItems(data.cuisines); cuisine.input.placeholder = 'Search individual cuisines'; }
        setBusy(false); message('');
    } catch (_) {
        if (version !== optionsVersion) return;
        retry.hidden = false; message(location.protocol === 'file:' ? 'Open this website through the Flask server, not directly as a file.' : 'Could not load options. Check that the Flask server is running, then retry.', 'error');
    } finally { clearTimeout(timer); }
}
retry.addEventListener('click', () => loadOptions(locality.value, locality.items.length === 0));

function validResponse(data, selection) {
    if (!data || data.status !== 'success' || !['OK','NO_MATCHES'].includes(data.code) || data.method !== 'observed_rating' ||
        data.data_version !== 'restaurants_v1' || data.historical_data !== true || typeof data.disclosure !== 'string' ||
        !data.selection || data.selection.locality !== selection.locality || data.selection.cuisine !== selection.cuisine || data.selection.min_rating !== selection.min_rating ||
        !Number.isInteger(data.total_matches) || data.total_matches < 0 || !Array.isArray(data.restaurants) ||
        data.restaurants.length !== Math.min(3, data.total_matches) || (data.code === 'NO_MATCHES') !== (data.restaurants.length === 0) ||
        !Array.isArray(data.matching_restaurants) || data.matching_restaurants.length > 3 ||
        (data.restaurants.length > 0 && data.matching_restaurants.length > 0)) return false;
    const ids = new Set();
    function validRow(row, referenceOnly) {
        if (!row || typeof row.candidate_entity_id !== 'string' || !/^ent_[a-f0-9]{64}$/.test(row.candidate_entity_id) || ids.has(row.candidate_entity_id)) return false;
        ids.add(row.candidate_entity_id);
        const validRating = Number.isFinite(row.rating) && row.rating >= 0 && row.rating <= 5;
        return typeof row.name === 'string' && row.name.trim() && row.locality === selection.locality &&
            Array.isArray(row.cuisines) && row.cuisines.length > 0 && row.cuisines.every(x => typeof x === 'string' && x.trim()) &&
            (referenceOnly ? ['eligible','invalid_or_missing','conflicting'].includes(row.rating_status) &&
                (row.rating_status === 'eligible' ? validRating && selection.min_rating !== null && row.rating < selection.min_rating : row.rating === null) &&
                row.cuisines.some(x => x.toLowerCase() === selection.cuisine) &&
                typeof row.exclusion_reason === 'string' && row.exclusion_reason.trim() : validRating) &&
            ['eligible','invalid_or_missing','conflicting'].includes(row.cost_status) &&
            (row.cost_status === 'eligible' ? Number.isFinite(row.estimated_cost_for_two) && row.estimated_cost_for_two > 0 : row.estimated_cost_for_two === null);
    }
    return data.restaurants.every(row => validRow(row, false)) && data.matching_restaurants.every(row => validRow(row, true));
}
function render(data) {
    results.hidden = false;
    const referenceOnly = !data.restaurants.length && data.matching_restaurants.length > 0;
    const rows = referenceOnly ? data.matching_restaurants : data.restaurants;
    document.getElementById('results-heading').textContent = referenceOnly ? 'Matching restaurants - not eligible recommendations' : 'Eligible recommendations';
    document.getElementById('selection-summary').textContent = `${locality.input.value} · ${cuisine.input.value}`;
    for (const row of rows) {
        const card = addText(cards, 'article', '', 'restaurant-card');
        addText(card, 'h3', row.name);
        addText(card, 'p', `Locality: ${row.locality}`);
        addText(card, 'p', `Cuisines: ${row.cuisines.join(', ')}`);
        addText(card, 'p', `Recorded rating: ${Number.isFinite(row.rating) ? row.rating + ' / 5' : 'Not available'}`, 'recorded-rating');
        addText(card, 'p', row.cost_status === 'eligible' ? `Estimated cost for two: ${row.estimated_cost_for_two.toLocaleString('en-IN', {
            style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2
        })}` : 'Estimated cost for two: Not available');
        if (referenceOnly) addText(card, 'p', `Why not eligible: ${row.exclusion_reason}`);
    }
    message(data.restaurants.length ? `Showing ${data.restaurants.length} of ${data.total_matches} matching restaurant${data.total_matches === 1 ? '' : 's'}.` :
        referenceOnly ? `No eligible recommendations. Showing ${rows.length} restaurant${rows.length === 1 ? '' : 's'} that match the locality and cuisine only.` :
        'No eligible restaurants match these selections. Try another cuisine, locality or minimum rating.', data.restaurants.length ? 'success' : 'empty');
}
form.addEventListener('submit', async e => {
    e.preventDefault(); if (busy) return;
    invalidate();
    const invalid = !locality.value ? locality : !cuisine.value ? cuisine : null;
    if (invalid) { invalid.input.setAttribute('aria-invalid', 'true'); invalid.input.focus(); message('Choose a supported locality and cuisine from the options.', 'validation'); return; }
    const selection = {locality:locality.value, cuisine:cuisine.value, min_rating:minimum.value === '' ? null : Number(minimum.value)};
    const version = ++requestVersion; const controller = new AbortController(); requestController = controller;
    const timer = setTimeout(() => controller.abort(), 10000);
    setBusy(true); message('Finding matching restaurants…', 'loading');
    try {
        const response = await fetch('/recommend', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(selection), signal:controller.signal});
        if (version !== requestVersion) return;
        if (!response.ok) throw new Error(response.status === 503 ? 'unavailable' : response.status === 400 ? 'validation' : 'server');
        const data = await response.json();
        if (version !== requestVersion) return;
        if (!validResponse(data, selection)) throw new Error('response');
        render(data);
    } catch (error) {
        if (version !== requestVersion) return;
        message(error.message === 'validation' ? 'Please choose supported options and try again.' :
            error.message === 'response' || error instanceof SyntaxError ? 'The service returned an unexpected response. Please try again.' :
            'Could not reach the recommendation service. Please try again.', 'error');
    } finally {
        clearTimeout(timer);
        if (version === requestVersion) { requestController = null; setBusy(false); }
    }
});
loadOptions(null, true);

// Contact submissions use the public Formspree endpoint configured in the form.
const contactForm = document.getElementById('contact-form');
contactForm.addEventListener('submit', async event => {
    event.preventDefault();
    const submit = contactForm.querySelector('button[type=submit]');
    const status = document.getElementById('contact-status');
    if (submit.disabled) return;
    if (!contactForm.reportValidity()) return;
    const data = new FormData(contactForm);
    for (const field of ['name','email','subject','message']) {
        const value = (data.get(field) || '').trim();
        if (!value) {
            status.dataset.code = 'validation'; status.textContent = 'Please complete all fields.';
            contactForm.elements.namedItem(field).focus(); return;
        }
        data.set(field, value);
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    submit.disabled = true; submit.textContent = 'Sending…';
    contactForm.setAttribute('aria-busy', 'true');
    status.dataset.code = 'sending'; status.textContent = '';
    try {
        const response = await fetch(contactForm.action, {
            method: 'POST', body: data, headers: {Accept: 'application/json'},
            credentials: 'omit', redirect: 'error', signal: controller.signal
        });
        const result = await response.json().catch(() => null);
        if (!response.ok) {
            status.dataset.code = 'provider-' + response.status;
            const invalidEmail = Array.isArray(result?.errors) && result.errors.some(error => error?.field === 'email');
            status.textContent = invalidEmail ? 'Please check your email address and try again.' :
                response.status === 400 || response.status === 422 ? 'Please check the form details and try again.' :
                response.status === 429 ? 'Too many requests. Please wait before trying again.' :
                'Your message could not be submitted. Please try again later.';
            return;
        }
        if (result?.ok !== true) throw new Error('unconfirmed');
        status.dataset.code = 'accepted';
        status.textContent = 'Message submitted. Thank you.'; contactForm.reset();
    } catch (error) {
        status.dataset.code = controller.signal.aborted ? 'timeout' : error.message === 'unconfirmed' ? 'unconfirmed' : 'network';
        status.textContent = controller.signal.aborted ? 'Submission timed out. Your details have been kept; please try again later.' :
            error.message === 'unconfirmed' ? 'The contact service did not confirm submission. Your details have been kept.' :
            'Could not confirm submission. Check your connection and try again.';
    } finally {
        clearTimeout(timer); submit.disabled = false; submit.textContent = 'Send Message';
        contactForm.setAttribute('aria-busy', 'false');
    }
});
