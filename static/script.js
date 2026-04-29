/* ============================================================================
   TripMate AI — Frontend JavaScript
   Handles search, filtering, view switching, and API communication
   ============================================================================ */

let currentResults = null;
let currentUserRequest = null;

// Set default dates
window.addEventListener('DOMContentLoaded', () => {
    const today = new Date();
    const departDate = new Date(today.getTime() + 14 * 24 * 60 * 60 * 1000);
    const returnDate = new Date(today.getTime() + 21 * 24 * 60 * 60 * 1000);
    
    document.querySelector('input[name="start_date"]').valueAsDate = departDate;
    document.querySelector('input[name="end_date"]').valueAsDate = returnDate;
});

/* ============================================================================
   Config Panel
   ============================================================================ */
function toggleConfig() {
    const panel = document.getElementById('configPanel');
    panel.classList.toggle('hidden');
}

/* ============================================================================
   Search Submission
   ============================================================================ */
async function handleSearch(event) {
    event.preventDefault();
    
    // Validate API key
    const openrouterKey = document.getElementById('openrouterKey').value.trim();
    if (!openrouterKey) {
        showError('Please provide your OpenRouter API key in the API Configuration section.');
        return;
    }

    // Collect form data
    const formData = new FormData(document.getElementById('travelForm'));
    
    const searchData = {
        departure: formData.get('departure'),
        destination: formData.get('destination'),
        start_date: formData.get('start_date'),
        end_date: formData.get('end_date'),
        budget: parseFloat(formData.get('budget')),
        interests: formData.get('interests'),
        openrouter_key: openrouterKey,
        secondary_key: document.getElementById('secondaryKey').value.trim() || null,
        flight_key: document.getElementById('flightKey').value.trim() || null,
        hotel_key: document.getElementById('hotelKey').value.trim() || null,
    };

    // Show loading
    showLoading(true);

    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(searchData),
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || 'Search failed');
        }

        currentResults = result.result;
        currentUserRequest = searchData;

        // Switch to results view
        displayResults();
        switchResultView('flights');

    } catch (error) {
        console.error('Search error:', error);
        showError(`Search failed: ${error.message}`);
    } finally {
        showLoading(false);
    }
}

function showError(message) {
    const errorEl = document.getElementById('errorMessage');
    errorEl.textContent = message;
    errorEl.classList.remove('hidden');
    setTimeout(() => errorEl.classList.add('hidden'), 6000);
}

function showLoading(show) {
    const overlay = document.getElementById('loadingOverlay');
    if (show) {
        overlay.classList.remove('hidden');
    } else {
        overlay.classList.add('hidden');
    }
}

/* ============================================================================
   Results Display
   ============================================================================ */
function displayResults() {
    document.getElementById('searchView').classList.add('hidden');
    document.getElementById('resultsView').classList.remove('hidden');
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

function resetSearch() {
    document.getElementById('searchView').classList.remove('hidden');
    document.getElementById('resultsView').classList.add('hidden');
    document.getElementById('errorMessage').classList.add('hidden');
    currentResults = null;
    currentUserRequest = null;
}

function switchResultView(viewName) {
    // Hide all views
    document.querySelectorAll('.result-view').forEach(v => v.classList.remove('active'));
    document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.filter-panel').forEach(p => p.classList.remove('active'));

    // Show selected view
    const viewMap = {
        'flights': 'flightsView',
        'hotels': 'hotelsView',
        'itinerary': 'itineraryView',
        'budget': 'budgetView',
    };

    const viewId = viewMap[viewName];
    if (viewId) {
        document.getElementById(viewId).classList.add('active');
    }

    // Activate corresponding tab
    const tabBtn = document.querySelector(`[data-view="${viewName}"]`);
    if (tabBtn) {
        tabBtn.classList.add('active');
    }

    // Show corresponding filters
    if (viewName === 'flights') {
        document.getElementById('flightFilters').classList.add('active');
        document.getElementById('hotelFilters').classList.remove('active');
        displayFlights();
    } else if (viewName === 'hotels') {
        document.getElementById('flightFilters').classList.remove('active');
        document.getElementById('hotelFilters').classList.add('active');
        displayHotels();
    } else if (viewName === 'itinerary') {
        displayItinerary();
    } else if (viewName === 'budget') {
        displayBudget();
    }
}

/* ============================================================================
   Flights Display
   ============================================================================ */
function displayFlights() {
    if (!currentResults || !currentResults.all_flights) return;

    const flights = currentResults.all_flights || [];
    const selectedFlight = currentResults.selected_flight || {};

    // Set header info
    document.getElementById('flightRoute').innerHTML = 
        `<strong>${currentResults.departure || ''} (${currentResults.origin_code || ''}) → ` +
        `${currentResults.destination || ''} (${currentResults.destination_code || ''})</strong>`;
    document.getElementById('flightDates').textContent = 
        `Searching flights for ${currentUserRequest.start_date} to ${currentUserRequest.end_date}`;

    // Render flight cards
    const flightsList = document.getElementById('flightsList');
    flightsList.innerHTML = '';

    flights.forEach(flight => {
        const isRecommended = flight.flight_numbers === selectedFlight.flight_numbers;
        const card = createFlightCard(flight, isRecommended);
        flightsList.appendChild(card);
    });
}

function createFlightCard(flight, isRecommended) {
    const card = document.createElement('div');
    card.className = 'card flight-card';

    const outbound = flight.outbound || {};
    const inbound = flight.return || null;

    const airline = flight.operating_airlines || flight.airline || 'N/A';
    const numStops = (outbound.num_stops || 0);
    const stopsClass = numStops === 0 ? 'pill-stop-0' : (numStops === 1 ? 'pill-stop-1' : 'pill-stop-2');
    const stopsLabel = outbound.stops_label || `${numStops} stops`;
    const stopsIcon = numStops === 0 ? '🟢' : (numStops === 1 ? '🟠' : '🔴');

    card.innerHTML = `
        <div class="flight-airline">
            <h4>${airline}</h4>
            <p class="caption">Flight ${flight.flight_numbers || 'N/A'}</p>
            ${isRecommended ? '<span class="pill pill-recommend">✅ RECOMMENDED</span>' : ''}
        </div>
        <div class="flight-leg">
            <p class="leg-time">${outbound.departure_time || 'N/A'} → ${outbound.arrival_time || 'N/A'}</p>
            <p class="caption">⏱️ ${outbound.total_duration || 'N/A'}</p>
            <p class="caption">📅 ${outbound.departure_date || 'N/A'} → ${outbound.arrival_date || 'N/A'}</p>
        </div>
        <div class="flight-leg">
            ${inbound ? `
                <p class="leg-time">${inbound.departure_time || 'N/A'} → ${inbound.arrival_time || 'N/A'}</p>
                <p class="caption">⏱️ ${inbound.total_duration || 'N/A'}</p>
                <p class="caption">📅 ${inbound.departure_date || 'N/A'} → ${inbound.arrival_date || 'N/A'}</p>
            ` : '<p class="caption">One-way flight</p>'}
        </div>
        <div class="flight-stops">
            <span class="pill ${stopsClass}">${stopsIcon} ${stopsLabel}</span>
        </div>
        <div class="flight-price">
            <p class="price-big">$${flight.price ? flight.price.toLocaleString('en-US', {maximumFractionDigits: 0}) : '0'}</p>
            <p class="price-sub">per person</p>
            <button class="btn btn-primary" onclick="selectFlight(this)" style="margin-top: 8px; padding: 6px 12px; font-size: 12px;">
                Select
            </button>
        </div>
    `;

    card.querySelector('button').onclick = () => {
        selectFlight(flight);
        document.querySelectorAll('.flight-card').forEach(c => c.style.border = '1px solid #f0d7bf');
        card.style.border = '2px solid #d2a85a';
    };

    if (isRecommended) {
        card.style.border = '2px solid #d2a85a';
    }

    return card;
}

function selectFlight(flight) {
    fetch('/api/select-flight', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ flight: flight }),
    }).catch(console.error);
}

function applyFlightFilters() {
    const maxPrice = parseFloat(document.getElementById('priceFilter').value);
    document.getElementById('priceValue').textContent = `$${maxPrice.toLocaleString()}`;

    const selectedStops = Array.from(document.querySelectorAll('#flightFilters input[type="checkbox"]:checked'))
        .map(cb => parseInt(cb.value));

    document.querySelectorAll('.flight-card').forEach(card => {
        let visible = true;

        // Price filter
        const priceText = card.querySelector('.price-big')?.textContent || '';
        const price = parseFloat(priceText.replace(/[^\d.]/g, '')) || 0;
        if (price > maxPrice) visible = false;

        // Stops filter
        if (selectedStops.length > 0) {
            const stopsText = card.querySelector('.flight-stops')?.textContent || '';
            let stopsCount = 0;
            if (stopsText.includes('🟢')) stopsCount = 0;
            else if (stopsText.includes('🟠')) stopsCount = 1;
            else stopsCount = 2;

            if (!selectedStops.includes(Math.min(stopsCount, 2))) visible = false;
        }

        card.style.display = visible ? 'grid' : 'none';
    });
}

/* ============================================================================
   Hotels Display
   ============================================================================ */
function displayHotels() {
    if (!currentResults || !currentResults.all_hotels) return;

    const hotels = currentResults.all_hotels || [];
    const selectedHotel = currentResults.selected_hotel || {};

    // Set banner image
    const bannerImg = document.getElementById('destinationBanner');
    fetch(`/api/destination-image?destination=${currentUserRequest.destination}`)
        .then(r => r.json())
        .then(data => { bannerImg.src = data.url; })
        .catch(() => { bannerImg.src = 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=900&q=80'; });

    // Set header info
    document.getElementById('hotelDest').textContent = `📍 ${currentUserRequest.destination}`;
    document.getElementById('hotelDates').textContent = 
        `Searching hotels for ${currentUserRequest.start_date} to ${currentUserRequest.end_date}`;

    // Render hotel cards
    const hotelsList = document.getElementById('hotelsList');
    hotelsList.innerHTML = '';

    hotels.forEach(hotel => {
        const isRecommended = hotel.id === selectedHotel.id || hotel.name === selectedHotel.name;
        const card = createHotelCard(hotel, isRecommended);
        hotelsList.appendChild(card);
    });
}

function createHotelCard(hotel, isRecommended) {
    const card = document.createElement('div');
    card.className = 'card hotel-card';

    const stars = Math.floor(hotel.stars || 0);
    const starsDisplay = stars > 0 ? '⭐'.repeat(stars) : '🏨';
    const score = hotel.review_score || 0;
    const scoreColor = score >= 8.5 ? 'green' : (score >= 7.0 ? 'orange' : 'red');

    const imgUrl = hotel.photo_url || 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=400&q=80';
    const pricePerNight = hotel.price_per_night || 0;
    const totalPrice = hotel.total_price || 0;
    const originalPrice = hotel.original_price || 0;

    let discountHTML = '';
    if (originalPrice && originalPrice > totalPrice) {
        const discount = Math.round((1 - totalPrice / originalPrice) * 100);
        discountHTML = `<span class="pill pill-deal">💰 ${discount}% OFF</span>`;
    }

    card.innerHTML = `
        <img src="${imgUrl}" class="hotel-image" alt="${hotel.name}">
        <div>
            ${isRecommended ? '<span class="pill pill-best">🏆 BEST VALUE</span>' : ''}
            <h4>${starsDisplay} ${hotel.name || 'N/A'}</h4>
            <div class="hotel-location">
                📍 ${hotel.neighbourhood || 'N/A'} · ${hotel.distance_from_centre || 'N/A'}
            </div>
            <div class="hotel-rating">
                <strong style="color: ${scoreColor === 'green' ? '#2e7d32' : (scoreColor === 'orange' ? '#f57c00' : '#c44b4b')}">
                    ${score} — ${hotel.review_label || ''}
                </strong>
                (${(hotel.review_count || 0).toLocaleString()} reviews)
            </div>
            <div class="hotel-amenities">
                ${hotel.free_cancellation ? '✅ Free Cancellation' : ''}
                ${hotel.is_preferred ? '⭐ Preferred' : ''}
            </div>
            <div style="border-top: 1px solid #f0d7bf; padding-top: 12px; margin-top: 12px;">
                <div class="hotel-prices">
                    <div class="price-item">
                        <p class="price-big">$${pricePerNight.toLocaleString('en-US', {maximumFractionDigits: 0})}</p>
                        <p class="price-sub">per night</p>
                    </div>
                    <div class="price-item">
                        <p class="price-sub">Total: <b>$${totalPrice.toLocaleString('en-US', {maximumFractionDigits: 0})}</b></p>
                        ${discountHTML}
                    </div>
                    <div>
                        <button class="btn btn-primary" onclick="selectHotel(this)" style="padding: 6px 12px; font-size: 12px;">
                            Select
                        </button>
                    </div>
                </div>
            </div>
        </div>
    `;

    card.querySelector('button').onclick = () => {
        selectHotel(hotel);
        document.querySelectorAll('.hotel-card').forEach(c => c.style.border = '1px solid #f0d7bf');
        card.style.border = '2px solid #d2a85a';
    };

    if (isRecommended) {
        card.style.border = '2px solid #d2a85a';
    }

    return card;
}

function selectHotel(hotel) {
    fetch('/api/select-hotel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ hotel: hotel }),
    }).catch(console.error);
}

function applyHotelFilters() {
    const maxPrice = parseFloat(document.getElementById('hotelPriceFilter').value);
    document.getElementById('hotelPriceValue').textContent = `$${maxPrice.toLocaleString()}`;

    const minRating = parseFloat(document.getElementById('ratingFilter').value);
    document.getElementById('ratingValue').textContent = minRating.toFixed(1);

    const freeCancel = document.getElementById('freeCancelFilter').checked;

    document.querySelectorAll('.hotel-card').forEach(card => {
        let visible = true;

        // Price filter
        const priceText = card.querySelector('.price-big')?.textContent || '';
        const price = parseFloat(priceText.replace(/[^\d.]/g, '')) || 0;
        if (price > maxPrice) visible = false;

        // Rating filter (if available, would need to be stored in data attributes)
        // For now, we'll skip this

        card.style.display = visible ? 'grid' : 'none';
    });
}

/* ============================================================================
   Itinerary Display
   ============================================================================ */
function displayItinerary() {
    if (!currentResults) return;

    // Set banner image
    const bannerImg = document.getElementById('itineraryBanner');
    fetch(`/api/destination-image?destination=${currentUserRequest.destination}`)
        .then(r => r.json())
        .then(data => { bannerImg.src = data.url; })
        .catch(() => { bannerImg.src = 'https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=900&q=80'; });

    document.getElementById('itineraryInfo').textContent = 
        `📍 ${currentUserRequest.destination} · ${currentUserRequest.start_date} to ${currentUserRequest.end_date}`;

    const itineraryContent = document.getElementById('itineraryContent');
    let text = currentResults.itinerary_text || '';
    
    // Convert simple markdown-like itinerary into clean HTML
    text = text.replace(/<br\s*\/?>/gi, '\n');
    text = text.replace(/\r\n/g, '\n');
    text = text.replace(/\r/g, '\n');

    function escapeHtml(s) {
        return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function markdownToHtml(md) {
        const lines = md.split('\n');
        let html = '';
        let inUl = false;
        let inOl = false;

        for (let rawLine of lines) {
            let line = rawLine.trim();
            if (!line) {
                // close lists if present
                if (inUl) { html += '</ul>'; inUl = false; }
                if (inOl) { html += '</ol>'; inOl = false; }
                html += '';
                continue;
            }

            // Headings: ### or ## or #
            if (/^###\s+/.test(line)) {
                if (inUl) { html += '</ul>'; inUl = false; }
                if (inOl) { html += '</ol>'; inOl = false; }
                html += `<h4>${escapeHtml(line.replace(/^###\s+/, ''))}</h4>`;
                continue;
            }
            if (/^##\s+/.test(line)) {
                if (inUl) { html += '</ul>'; inUl = false; }
                if (inOl) { html += '</ol>'; inOl = false; }
                html += `<h3>${escapeHtml(line.replace(/^##\s+/, ''))}</h3>`;
                continue;
            }
            if (/^#\s+/.test(line)) {
                if (inUl) { html += '</ul>'; inUl = false; }
                if (inOl) { html += '</ol>'; inOl = false; }
                html += `<h2>${escapeHtml(line.replace(/^#\s+/, ''))}</h2>`;
                continue;
            }

            // Unordered list items
            if (/^[-*]\s+/.test(line)) {
                if (!inUl) { html += '<ul class="itinerary-list">'; inUl = true; }
                html += `<li>${escapeHtml(line.replace(/^[-*]\s+/, ''))}</li>`;
                continue;
            }

            // Ordered list items (1.  or 1)
            if (/^\d+[.)]\s+/.test(line)) {
                if (!inOl) { html += '<ol class="itinerary-list">'; inOl = true; }
                html += `<li>${escapeHtml(line.replace(/^\d+[.)]\s+/, ''))}</li>`;
                continue;
            }

            // Plain lines: treat as paragraph or small paragraph
            if (inUl) { html += '</ul>'; inUl = false; }
            if (inOl) { html += '</ol>'; inOl = false; }
            html += `<p>${escapeHtml(line)}</p>`;
        }

        if (inUl) { html += '</ul>'; }
        if (inOl) { html += '</ol>'; }
        return html;
    }

    const formatted = markdownToHtml(text);
    itineraryContent.innerHTML = formatted || '<p>No itinerary available.</p>';
    // Populate raw text area (escaped) for embed/toggle
    const rawEl = document.getElementById('itineraryRaw');
    try {
        rawEl.textContent = text.trim() || 'No itinerary available.';
    } catch (e) {
        rawEl.textContent = String(text);
    }
}

function toggleRawItinerary() {
    const rawEl = document.getElementById('itineraryRaw');
    const btn = document.getElementById('toggleRawBtn');
    if (!rawEl || !btn) return;
    const isHidden = rawEl.classList.toggle('hidden');
    // Update ARIA and button label
    rawEl.setAttribute('aria-hidden', isHidden ? 'true' : 'false');
    btn.textContent = isHidden ? 'View Raw Text' : 'Hide Raw Text';
    if (!isHidden) rawEl.scrollIntoView({ behavior: 'smooth' });
}

/* ============================================================================
   Budget Display
   ============================================================================ */
function displayBudget() {
    if (!currentResults) return;

    const cb = currentResults.cost_summary || {};
    const totalCost = cb.total_cost || 0;
    const budget = currentUserRequest.budget || 1;
    const remaining = budget - totalCost;

    // Update budget cards
    document.getElementById('flightCost').textContent = `$${(cb.flight_cost || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}`;
    document.getElementById('hotelCost').textContent = `$${(cb.hotel_cost || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}`;
    document.getElementById('activityCost').textContent = `$${(cb.activity_cost || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}`;
    document.getElementById('totalCost').textContent = `$${totalCost.toLocaleString('en-US', {maximumFractionDigits: 0})}`;

    // Budget status
    const statusEl = document.getElementById('budgetStatus');
    if (cb.within_budget) {
        statusEl.className = 'budget-status within';
        statusEl.textContent = `✅ Within Budget — $${remaining.toLocaleString('en-US', {maximumFractionDigits: 0})} remaining from your $${budget.toLocaleString('en-US', {maximumFractionDigits: 0})} budget`;
    } else {
        statusEl.className = 'budget-status over';
        statusEl.textContent = `❌ Over Budget — $${Math.abs(remaining).toLocaleString('en-US', {maximumFractionDigits: 0})} over your $${budget.toLocaleString('en-US', {maximumFractionDigits: 0})} budget`;
    }

    // Progress bar
    const pct = Math.min(totalCost / Math.max(budget, 1), 1.0);
    const progressBar = document.getElementById('budgetProgress');
    progressBar.style.width = `${pct * 100}%`;

    // Breakdown details
    const flight = currentResults.selected_flight || {};
    const hotel = currentResults.selected_hotel || {};

    document.getElementById('flightDetail').innerHTML = 
        `Airline: ${flight.airline || 'N/A'}<br>Price: $${(flight.price || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}`;

    document.getElementById('hotelDetail').innerHTML = 
        `Hotel: ${hotel.name || 'N/A'}<br>$${(hotel.price_per_night || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}/night`;

    document.getElementById('tripDuration').innerHTML = 
        `Check-in: ${currentUserRequest.start_date}<br>Check-out: ${currentUserRequest.end_date}`;
}
