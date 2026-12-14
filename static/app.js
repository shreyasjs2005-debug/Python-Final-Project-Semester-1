"use strict";

// JavaScript handles the interface. The Python API owns all booking rules,
// price calculation, availability checks, JSON storage, and ticket generation.
const $ = (id) => document.getElementById(id);
const state = { config: null, view: "home", flights: [], flight: null, seat: null,
  occupied: [], baggage: 0, quote: null, booking: null, submitting: false, quoteVersion: 0,
  tripType: "one_way", returnFlights: [], returnFlight: null, returnSeat: null, returnOccupied: [], seatLeg: "outbound" };
const money = (value) => "Rp " + new Intl.NumberFormat("id-ID", {maximumFractionDigits: 0}).format(value);
const escapeHTML = (value) => String(value).replace(/[&<>"']/g, (character) =>
  ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[character]));
const icon = (name) => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const city = (code) => state.config.airports[code] || code;
const dateText = (value) => new Date(value + "T12:00:00").toLocaleDateString("en-GB", {
  weekday: "short", day: "numeric", month: "short", year: "numeric"});

// The counters only collect a choice; Python validates and prices the party.
state.partyCounts = {adults:1, children:0, infants:0};
state.passengers = [{name:'',kind:'adult',seat:null,return_seat:null,guardian_index:null}];
state.activePassenger = 0;
state.cabin = 'Economy';
let passengerDraft = null;
function partySummary(counts = state.partyCounts) {
  return [['adults','adult','adults'],['children','child','children'],['infants','infant','infants']]
    .filter(([key]) => counts[key]).map(([key,one,many]) => `${counts[key]} ${counts[key] === 1 ? one : many}`).join(' · ');
}
function seatedCount() { return state.partyCounts.adults + state.partyCounts.children; }
function passengerLabel(person,index) {
  const number = state.passengers.slice(0,index+1).filter(p=>p.kind===person.kind).length;
  return person.kind[0].toUpperCase()+person.kind.slice(1)+' '+number;
}
function clearPartySeats(leg) {
  state.passengers.forEach(person => { person[leg === 'return' ? 'return_seat' : 'seat'] = null; });
  if (leg === 'return') state.returnSeat = null; else state.seat = null;
}
function updatePassengerCounters() {
  const total = Object.values(passengerDraft).reduce((a,b)=>a+b,0);
  for (const key of ['adults','children','infants']) {
    $('count-'+key).textContent = passengerDraft[key];
    document.querySelector(`[data-passenger-kind="${key}"][data-step="-1"]`).disabled = key === 'adults' ? passengerDraft.adults <= Math.max(1,passengerDraft.infants) : passengerDraft[key] <= 0;
    document.querySelector(`[data-passenger-kind="${key}"][data-step="1"]`).disabled = total >= state.config.passenger_rules.max_total || (key === 'infants' && passengerDraft.infants >= passengerDraft.adults);
  }
  $('passenger-counter-note').textContent = `${total} of ${state.config.passenger_rules.max_total} passengers · One adult per lap infant`;
}
function openPassengerPicker() {
  passengerDraft = {...state.partyCounts};
  document.querySelector(`input[name="cabin-preference"][value="${state.cabin}"]`).checked = true;
  updatePassengerCounters();
  $('passengers-dialog').showModal();
}
function applyPassengers() {
  const nextCabin = document.querySelector('input[name="cabin-preference"]:checked').value;
  if (JSON.stringify(passengerDraft) !== JSON.stringify(state.partyCounts)) {
    const old = state.passengers;
    state.passengers = [];
    for (const [key,kind] of [['adults','adult'],['children','child'],['infants','infant']]) {
      const previous = old.filter(p=>p.kind===kind);
      for (let i=0;i<passengerDraft[key];i++) state.passengers.push({name:previous[i]?.name || '',kind,seat:null,return_seat:null,guardian_index:kind==='infant' ? i : null});
    }
    state.partyCounts = {...passengerDraft};
    state.flight = state.returnFlight = null;
    state.seat = state.returnSeat = null;
    state.quote = null;
    state.quoteVersion++;
  }
  state.cabin = nextCabin;
  $('results-cabin').value = nextCabin;
  $('passenger-summary').textContent = partySummary()+' · '+state.cabin;
  $('passengers-dialog').close();
}
function renderPassengerFields() {
  $('passenger-fields').innerHTML = state.passengers.map((person,index) => {
    const id = index ? 'passenger-name-'+index : 'passenger-name';
    const lap = person.kind === 'infant' ? `<p class="lap-infant-note">On Adult ${person.guardian_index+1}'s lap · No separate seat · 10% fare</p>` : '';
    return `<div class="passenger-entry"><label for="${id}">${passengerLabel(person,index)} · Full name</label><input id="${id}" data-passenger-name="${index}" type="text" minlength="2" maxlength="80" value="${escapeHTML(person.name)}" placeholder="Name as on travel document" autocomplete="off" required>${lap}</div>`;
  }).join('');
  $('passenger-panel-caption').textContent = partySummary() + '. One booking for everyone.';
}
function renderSeatPassengerPicker() {
  $('seat-passenger').innerHTML = state.passengers.map((person,index) => person.kind === 'infant' ? '' : `<option value="${index}" ${state.activePassenger === index ? 'selected' : ''}>${escapeHTML(passengerLabel(person,index))}${person.name ? ' · '+escapeHTML(person.name) : ''}${person[state.seatLeg==='return' ? 'return_seat' : 'seat'] ? ' · '+person[state.seatLeg==='return' ? 'return_seat' : 'seat'] : ''}</option>`).join('');
  $('seat-instructions').textContent = `Choose a seat for ${passengerLabel(state.passengers[state.activePassenger],state.activePassenger)}. Every adult and child needs a seat on each flight. Infants travel on an adult’s lap.`;
}
function passengerTable(people, returning=false, withPrice=false) {
  return `<div class="passenger-table-wrap"><table class="passenger-table"><thead><tr><th>Passenger</th><th>Type</th><th>Seat</th>${withPrice ? '<th>Fare</th>' : ''}</tr></thead><tbody>${people.map(person => {
    const seat = returning ? person.return_seat : person.seat;
    const guardian = person.kind==='infant' ? `On ${escapeHTML(people[person.guardian_index]?.name || 'adult')}'s lap` : escapeHTML(seat || 'Not selected');
    return `<tr><td>${escapeHTML(person.name)}</td><td>${escapeHTML(person.kind)}</td><td>${guardian}</td>${withPrice ? `<td>${money(person.total)}</td>` : ''}</tr>`;
  }).join('')}</tbody></table></div>`;
}

async function api(path, body) {
  let response;
  try {
    response = await fetch(path, body === undefined ? {cache: "no-store"} : {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  } catch (error) {
    throw new Error("Cannot reach the Python server. Keep main.py running. If you were confirming a booking or cancellation, check My trips before trying again.");
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "This request could not be completed.");
  return result;
}

function notice(message, success = false) {
  $("notice-text").textContent = message;
  $("notice").classList.toggle("success", success);
  $("notice").hidden = false;
}

function navigate(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach((section) => { section.hidden = section.id !== "view-" + view; });
  document.querySelectorAll(".nav-link").forEach((button) => {
    const current = view === "help" ? "help" : ["trips", "ticket"].includes(view) ? "trips" : "home";
    button.classList.toggle("is-active", button.dataset.nav === current);
    if (button.dataset.nav === current) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  window.scrollTo(0, 0);
  $("main").focus({preventScroll: true});
  syncHeroVideo();
}

// The complete user-supplied combined video plays from start to finish and loops.
// Audio is muted, and playback pauses away from the home page.
let heroVideoPaused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function syncHeroVideo() {
  const video = $('hero-video');
  const button = $('hero-video-toggle');
  video.muted = true;
  button.textContent = heroVideoPaused ? 'Play video' : 'Pause video';
  button.setAttribute('aria-label', heroVideoPaused ? 'Play background video' : 'Pause background video');
  if (heroVideoPaused || state.view !== 'home' || document.hidden) video.pause();
  else video.play().catch(() => {
    // Autoplay may be restricted by the browser; offer an explicit play action.
    heroVideoPaused = true;
    button.textContent = 'Play video';
    button.setAttribute('aria-label', 'Play background video');
  });
}
$('hero-video-toggle').addEventListener('click', () => { heroVideoPaused = !heroVideoPaused; syncHeroVideo(); });
document.addEventListener('visibilitychange', syncHeroVideo);
syncHeroVideo();

function home() {
  state.flight = null;
  state.returnFlight = null;
  state.seat = state.returnSeat = null;
  state.quote = null;
  state.quoteVersion++;
  navigate("home");
}
function setTripType() {
  state.tripType = document.querySelector('input[name="trip-type"]:checked').value;
  const round = state.tripType === "round_trip";
  $("return-date-field").hidden = !round;
  $("return-date").disabled = !round;
  $("return-date").required = round;
  document.querySelector('.search-fields').classList.toggle('round-trip', round);
  updateReturnDate();
}
function updateReturnDate() {
  const departure = $("departure").value;
  $("return-date").min = departure || state.config.min_date;
  if (!$("return-date").value || $("return-date").value < departure) {
    const value = new Date((departure || state.config.default_date) + "T12:00:00");
    value.setDate(value.getDate() + 7);
    const iso = `${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,'0')}-${String(value.getDate()).padStart(2,'0')}`;
    $("return-date").value = iso > state.config.max_date ? state.config.max_date : iso;
  }
  $("return-weekday").textContent = $("return-date").value ? dateText($("return-date").value) : "Choose your return date";
}
function journeyFields() {
  const fields = {trip_type: state.tripType, flight_id: state.flight.flight_id,
    seat: state.seat, passengers: state.passengers, baggage_kg: state.baggage, fare_family: state.flight.fare_family};
  if (state.tripType === "round_trip") {
    fields.return_flight_id = state.returnFlight.flight_id;
    fields.return_seat = state.returnSeat;
    fields.return_fare_family = state.returnFlight.fare_family;
  }
  return fields;
}
function seatsReady() {
  return state.flight && (state.tripType !== 'round_trip' || state.returnFlight) && state.passengers.every(p => p.kind === 'infant' || (p.seat && (state.tripType !== 'round_trip' || p.return_seat)));
}
function currentLeg() {
  const person = state.passengers[state.activePassenger];
  return state.seatLeg === 'return' ? {flight:state.returnFlight, seat:person.return_seat, occupied:state.returnOccupied}
    : {flight:state.flight, seat:person.seat, occupied:state.occupied};
}
function validPassenger() {
  return state.passengers.every(person => { const value = person.name.trim().replace(/\s+/g,' '); return Array.from(value).length >= 2 && Array.from(value).length <= 80 && /\p{L}/u.test(value); });
}

function updateWeekday() {
  const value = $("departure").value;
  $("departure-weekday").textContent = value ? new Date(value + "T12:00:00").toLocaleDateString("en-GB", {weekday: "long"}) : "Choose your travel date";
}

async function searchFlights(event) {
  if (event) event.preventDefault();
  const button = $("search-button");
  button.disabled = true;
  button.textContent = "Searching…";
  try {
    const params = new URLSearchParams({origin: $("origin").value, destination: $("destination").value,
      date: $("departure").value, trip_type: state.tripType, ...state.partyCounts});
    if (state.tripType === "round_trip") params.set("return_date", $("return-date").value);
    const result = await api("/api/flights?" + params);
    state.expandedFares = {};
    state.flights = result.flights;
    state.returnFlights = result.return_flights;
    state.flight = state.returnFlight = null;
    state.seat = state.returnSeat = null;
    state.seatLeg = "outbound";
    state.activePassenger = 0;
    clearPartySeats("outbound"); clearPartySeats("return");
    state.quote = null;
    state.quoteVersion++;
    renderResults();
    navigate("results");
    $("notice").hidden = true;
  } catch (error) { notice(error.message); }
  finally { button.disabled = false; button.textContent = "Search flights"; }
}

const fareProduct = (flight) => state.config.fare_products[flight.fare_family || 'standard'];
const fareLabel = (flight) => fareProduct(flight).cabin + ' · ' + fareProduct(flight).name;
function refundLabel(fare) { return fare.refund_percent ? '75% refund (25% cancellation fee)' : 'Non-refundable'; }
function fareBenefits(fare) {
  return [
    ['Cabin', fare.cabin],
    ['Seat selection', 'Included — no extra charge'],
    ['Checked baggage', fare.baggage],
    ['Cancellation refund', refundLabel(fare)],
  ];
}

function fareCardsHTML(flight, index, leg, cabin) {
  const fares = flight.fares.filter(fare => fare.cabin === cabin);
  return `<section class="fare-options" aria-label="${cabin} fare options"><div class="fare-options-heading"><h3>${cabin} fare conditions</h3><p>Compare your fare, then select your flight.</p></div><div class="fare-options-grid ${cabin === 'Economy' ? 'single-fare' : ''}">${fares.map(fare => `
    <article class="fare-option"><h4 class="fare-option-title ${cabin === 'Business' ? 'business-title' : ''}">${fare.name}</h4><div class="fare-option-price"><strong>${money(fare.party_total)}</strong><small>Entire group · ${money(fare.price)} per adult / child</small><button class="button primary" data-select-flight="${index}" data-flight-leg="${leg}" data-fare-family="${fare.id}" ${fare.can_book_party ? '' : 'disabled'}>${fare.can_book_party ? 'Select flight' : 'Not enough seats'}</button></div><dl class="fare-features"><div><dt>Baggage allowance</dt><dd>${fare.baggage} included</dd></div><div><dt>Seat choice</dt><dd>Included · No seat fee</dd></div><div><dt>Refund</dt><dd>${refundLabel(fare)}</dd></div></dl><button class="text-button fare-more" data-fare-details="${index}" data-flight-leg="${leg}" data-fare-cabin="${cabin}">More details</button></article>`).join('')}</div></section>`;
}
function openFareDetails(index, leg, cabin) {
  const flight = (leg === 'return' ? state.returnFlights : state.flights)[index];
  const fares = flight.fares.filter(fare => fare.cabin === cabin);
  $('fare-details-title').textContent = cabin + ' Class · SkyAir BINUS';
  $('fare-details-content').innerHTML = `<p class="fare-preview-note">Compare the price, seats, baggage and cancellation refund before choosing your fare.</p><div class="fare-table-scroll" tabindex="0" aria-label="Scrollable fare comparison"><table class="fare-comparison"><thead><tr><th scope="col">Features</th>${fares.map(fare => `<th scope="col">${fare.name}<small>${money(fare.price)}</small></th>`).join('')}</tr></thead><tbody>${fareBenefits(fares[0]).map(([label],row) => `<tr><th scope="row">${label}</th>${fares.map(fare => `<td>${fareBenefits(fare)[row][1]}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  $('fare-details-dialog').showModal();
}
function flightCards(flights, leg) {
  const selected = leg === 'return' ? state.returnFlight : state.flight;
  return flights.map((flight,index) => {
    const chosen = selected?.flight_id === flight.flight_id;
    const expanded = state.expandedFares?.[leg];
    const openCabin = expanded?.index === index ? expanded.cabin : null;
    const compatible = leg !== 'return' || !state.flight || new Date(flight.departure_at) >= new Date(state.flights.find(f => f.flight_id === state.flight.flight_id).arrival_at);
    const duration = `${Math.floor(flight.duration_minutes / 60)}h ${flight.duration_minutes % 60}m`;
    return `<article class="panel schedule-card ${chosen ? 'selected-flight' : ''}"><div class="schedule-main ${$('results-cabin').value === 'all' ? '' : 'one-cabin'}"><div class="schedule-route"><div class="schedule-topline"><span>Non-stop · ${duration}</span><img src="/assets/skyair-binus-logo.png" alt="SkyAir BINUS" width="110" height="55"></div><div class="schedule-times"><div><strong>${flight.departure}</strong><span>${flight.origin}</span><small>${dateText(flight.travel_date)}</small></div><span class="schedule-line" aria-hidden="true">✈</span><div><strong>${flight.arrival}</strong><span>${flight.destination}</span><small>${dateText(flight.arrival_at.slice(0,10))}</small></div></div><div class="schedule-number">${flight.number} · ${leg === 'return' ? 'Return' : 'Outbound'}${chosen ? ` · Selected: ${fareProduct(selected).name}` : ''}</div><details class="flight-details"><summary>Flight details</summary><p>SkyAir BINUS ${flight.number} · Direct flight · ${city(flight.origin)} to ${city(flight.destination)} · Duration ${duration}. Times are local to each airport. Economy: rows 3–8. Business: rows 1–2.</p></details>${compatible ? '' : '<p class="incompatible-return">Departs before your outbound flight arrives. Choose a later return.</p>'}</div>${['Economy','Business'].filter(cabin => $('results-cabin').value === 'all' || $('results-cabin').value === cabin).map(cabin => {
      const fare = flight.fares.find(f => f.cabin === cabin);
      const expandedHere = openCabin === cabin;
      return `<div class="cabin-price ${cabin.toLowerCase()}"><h3>${cabin}</h3><strong>${money(fare.party_total)}</strong><small>From · Entire group</small><span class="cabin-availability">${fare.available_seats} cabin seats available</span><button class="button secondary" id="fare-toggle-${leg}-${index}-${cabin}" data-expand-fares="${index}" data-flight-leg="${leg}" data-fare-cabin="${cabin}" aria-expanded="${expandedHere}" aria-controls="fare-options-${leg}-${index}" ${!compatible || !fare.can_book_party ? 'disabled' : ''}>${expandedHere ? 'Hide options ↑' : 'Select ↓'}</button></div>`;
    }).join('')}</div><div id="fare-options-${leg}-${index}" ${openCabin ? '' : 'hidden'}>${openCabin ? fareCardsHTML(flight,index,leg,openCabin) : ''}</div></article>`;
  }).join('');
}

function renderResults() {
  const round = state.tripType === "round_trip";
  const origin = $("origin").value, destination = $("destination").value;
  const arrow = `<svg class="summary-route-arrow" viewBox="0 0 84 32" role="img" aria-label="${round ? 'Round trip' : 'One way'}"><path d="M3 ${round ? 10 : 16}H74" stroke="currentColor" stroke-width="2" stroke-dasharray="3 3"/><path d="M74 ${round ? 5 : 11}l8 5-8 5z" fill="currentColor"/>${round ? '<path d="M81 24H10" stroke="currentColor" stroke-width="2" stroke-dasharray="3 3"/><path d="M10 19l-8 5 8 5z" fill="currentColor"/>' : ''}</svg>`;
  $("results-title").innerHTML = `<span>${escapeHTML(city(origin))} (${escapeHTML(origin)})</span>${arrow}<span>${escapeHTML(city(destination))} (${escapeHTML(destination)})</span>`;
  const cabin = $("results-cabin").value === 'all' ? 'Economy / Business' : $("results-cabin").value;
  $("results-subtitle").innerHTML = `<span>${escapeHTML(dateText($("departure").value))}${round ? ' — '+escapeHTML(dateText($("return-date").value)) : ''}</span><span class="summary-separator" aria-hidden="true">•</span><span>${cabin}</span><span class="summary-separator" aria-hidden="true">•</span><span class="summary-passengers">${icon('person')}${escapeHTML(partySummary())}</span>`;
  $("results-passengers").textContent = (round ? 'Round trip' : 'One way') + '. All times are local to each airport.';
  document.querySelectorAll('.journey-summary-slot').forEach(slot => {
    slot.innerHTML = document.querySelector('.search-summary-bar').outerHTML
      .replace('id="change-search"', 'data-change-search="true"')
      .replace(/\sid="[^"]*"/g, '');
  });
  $("flight-results").innerHTML = flightCards(state.flights, 'outbound') || '<div class="panel empty-state"><h2>No flights found</h2></div>';
  $("return-flight-section").hidden = !round;
  $("flight-selection-summary").hidden = !round;
  if (round) {
    $("return-results-caption").textContent = city($("destination").value) + " to " + city($("origin").value) + " · " + dateText($("return-date").value);
    $("return-flight-results").innerHTML = flightCards(state.returnFlights, 'return');
    $("flight-selection-summary").innerHTML = `<div><strong>One booking. Both flights.</strong><p>${state.flight ? 'Outbound selected' : 'Choose an outbound flight'} · ${state.returnFlight ? 'Return selected' : 'Choose a return flight'}</p></div><button class="button primary" id="continue-to-seats" ${state.flight && state.returnFlight ? '' : 'disabled'}>Continue to passengers</button>`;
  }
}

async function chooseFlight(index, leg = "outbound", family = "eco_comfort") {
  const flight = (leg === "return" ? state.returnFlights : state.flights)[index];
  if (!flight || state.submitting) return;
  state.submitting = true;
  try {
    const result = await api("/api/flights/" + encodeURIComponent(flight.flight_id) + "/seats?fare_family=" + encodeURIComponent(family));
    if (leg === "return") {
      if (state.returnFlight?.flight_id !== flight.flight_id || state.returnFlight?.fare_family !== family) clearPartySeats("return");
      state.returnFlight = result.flight;
      state.returnOccupied = result.occupied;
      state.passengers.forEach(p => { if (result.occupied.includes(p.return_seat)) p.return_seat = null; });
    } else {
      if (state.flight?.flight_id !== flight.flight_id || state.flight?.fare_family !== family) clearPartySeats("outbound");
      if (state.returnFlight) {
        const inbound = state.returnFlights.find(f => f.flight_id === state.returnFlight.flight_id);
        if (new Date(inbound.departure_at) < new Date(flight.arrival_at)) { state.returnFlight = null; clearPartySeats("return"); }
      }
      state.flight = result.flight;
      state.occupied = result.occupied;
      state.passengers.forEach(p => { if (result.occupied.includes(p.seat)) p.seat = null; });
    }
    state.seat = state.passengers[0].seat; state.returnSeat = state.passengers[0].return_seat;
    state.quote = null;
    state.quoteVersion++;
    if (state.tripType === "round_trip") renderResults();
    else showSeats();
    $("notice").hidden = true;
  } catch (error) { notice(error.message); }
  finally { state.submitting = false; }
}
function showSeats(stage = "passengers") {
  if (!state.flight || (state.tripType === "round_trip" && !state.returnFlight)) return;
  renderPassengerFields();
  setPassengerStage(stage === "seats" && validPassenger() ? "seats" : "passengers");
  navigate("seats");
  $("leg-tabs").hidden = state.tripType !== "round_trip";
  $("passenger-form").querySelector('label[for="baggage"]').textContent = state.tripType === "round_trip" ? "Extra baggage per adult/child, each flight" : "Extra baggage per adult/child";
  $("seat-note").textContent = "Seat selection is included in your chosen fare. Economy: rows 3–8. Business: rows 1–2. Baggage below is extra to each fare’s included allowance.";
  updateSeatLeg();
  requestQuote();
}
function setPassengerStage(stage) {
  const passengerStep = stage === 'passengers';
  $('view-seats').dataset.stage = stage;
  document.querySelector('#view-seats .seat-panel').hidden = passengerStep;
  $('passenger-fields').hidden = !passengerStep;
  $('continue-passengers').hidden = !passengerStep;
  $('continue-passengers').disabled = !validPassenger();
  $('seat-extras-form').hidden = passengerStep;
  $('edit-passenger-names').hidden = passengerStep;
  $('passenger-stage-title').textContent = passengerStep ? 'Who’s travelling?' : 'Choose your seats & extras';
  $('passenger-heading').textContent = passengerStep ? 'Passenger details' : 'Your group & fare';
  document.querySelectorAll('#view-seats .steps li').forEach((item,index) => {
    const active = index === (passengerStep ? 1 : 2);
    item.classList.toggle('current',active);
    item.classList.toggle('complete',index < (passengerStep ? 1 : 2));
    if (active) item.setAttribute('aria-current','step'); else item.removeAttribute('aria-current');
  });
}

function updateSeatLeg() {
  const leg = currentLeg();
  $("seat-flight-caption").textContent = `${state.seatLeg === 'return' ? 'Return' : 'Outbound'} · ${leg.flight.number} · ${city(leg.flight.origin)} to ${city(leg.flight.destination)} · ${dateText(leg.flight.travel_date)} · ${fareLabel(leg.flight)} · ${fareProduct(leg.flight).baggage} included`;
  document.querySelectorAll('[data-seat-leg]').forEach(button => {
    const active = button.dataset.seatLeg === state.seatLeg;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', String(active));
    const seat = button.dataset.seatLeg === 'return' ? state.returnSeat : state.seat;
    button.textContent = (button.dataset.seatLeg === 'return' ? 'Return seat' : 'Outbound seat') + (seat ? ' · '+seat : '');
  });
  renderSeatPassengerPicker();
  renderSeatMap();
}

function renderSeatMap() {
  const product = fareProduct(currentLeg().flight);
  const business = product.cabin === 'Business';
  const rows = currentLeg().flight.fare_family === 'standard' ? [1,2,3,4,5,6,7,8] : business ? [1,2] : [3,4,5,6,7,8];
  $("seat-map").innerHTML = rows.map(row => {
    return `<div class="seat-row">${"ABCDEF".split("").map((letter, column) => {
      const seat = row + letter;
      const field = state.seatLeg === 'return' ? 'return_seat' : 'seat';
      const assigned = state.passengers.findIndex((p,i) => i !== state.activePassenger && p.kind !== 'infant' && p[field] === seat);
      const booked = currentLeg().occupied.includes(seat) || assigned !== -1;
      return `${column === 3 ? '<span class="aisle" aria-hidden="true"></span>' : ""}<button type="button" data-seat="${seat}" class="seat-button ${booked ? "booked" : currentLeg().seat === seat ? "selected" : ""}" aria-label="Seat ${seat}${assigned !== -1 ? ", assigned to " + passengerLabel(state.passengers[assigned],assigned) : booked ? ", booked" : ""}" aria-pressed="${currentLeg().seat === seat}" ${booked ? "disabled" : ""}>${seat}</button>`;
    }).join("")}</div>`;
  }).join("");
  $("seat-count").textContent = (rows.length * 6 - currentLeg().occupied.filter(seat => rows.includes(Number(seat.slice(0,-1)))).length) + " available · " + product.cabin;
}

function selectSeat(seat) {
  const field = state.seatLeg === 'return' ? 'return_seat' : 'seat';
  if (currentLeg().occupied.includes(seat) || state.passengers.some((p,i)=>i!==state.activePassenger && p[field]===seat)) return;
  state.passengers[state.activePassenger][field] = seat;
  state.seat = state.passengers[0].seat;
  state.returnSeat = state.passengers[0].return_seat;
  updateSeatLeg();
  requestQuote();
}

function paintQuote(loading = false) {
  const round = state.tripType === "round_trip";
  $("selected-seat-label").textContent = state.passengers.map((p,i) => `${passengerLabel(p,i)}: ${p.kind === 'infant' ? 'Adult '+(p.guardian_index+1)+"’s lap" : (p.seat || 'Choose outbound seat')+(round ? ' / '+(p.return_seat || 'Choose return seat') : '')}`).join('\n');
  $("fare-base").textContent = state.quote ? money(state.quote.base_fare) : '—';
  $("fare-seat").textContent = state.quote ? money(state.quote.seat_fee) : '—';
  $("fare-baggage").textContent = state.quote ? money(state.quote.baggage_fee) : '—';
  $("fare-total").textContent = loading ? 'Calculating…' : state.quote ? money(state.quote.total) : 'Select all passenger seats';
  $("continue-passengers").disabled = !validPassenger();
  $("review-button").disabled = !state.quote || !seatsReady() || !validPassenger() || loading;
}
async function requestQuote() {
  const version = ++state.quoteVersion;
  state.quote = null;
  if (!seatsReady()) { paintQuote(); return; }
  paintQuote(true);
  try {
    const result = await api('/api/quote', journeyFields());
    if (version !== state.quoteVersion) return;
    state.quote = result;
    paintQuote();
  } catch (error) {
    if (version !== state.quoteVersion) return;
    paintQuote(); notice(error.message);
  }
}

function fareHTML(quote) {
  return `<dl class="fare-breakdown"><div><dt>Base fare</dt><dd>${money(quote.base_fare)}</dd></div><div><dt>Seat selection</dt><dd>${money(quote.seat_fee)}</dd></div><div><dt>Additional baggage</dt><dd>${money(quote.baggage_fee)}</dd></div></dl><div class="total-fare"><span>TOTAL FARE</span><strong>${money(quote.total)}</strong></div>`;
}

function reviewLegHTML(leg, index) {
  const flight = leg.flight;
  return `<section class="journey-leg-review"><span class="journey-leg-label">${index ? 'Return flight' : 'Outbound flight'}</span><h2 class="review-route">${escapeHTML(city(flight.origin))} to ${escapeHTML(city(flight.destination))}</h2><p class="muted">${escapeHTML(flight.number)} · ${escapeHTML(dateText(flight.travel_date))}</p><div class="review-timing"><div><strong>${escapeHTML(flight.departure)}</strong><p>${escapeHTML(flight.origin)} · Departure</p></div><div class="route-line"><span>Non-stop</span></div><div><strong>${escapeHTML(flight.arrival)}</strong><p>${escapeHTML(flight.destination)} · Arrival</p></div></div><div class="detail-grid"><div><span class="detail-label">Seat</span><span class="detail-value">${escapeHTML((leg.seats || [leg.seat]).join(", "))} · ${escapeHTML(fareLabel(flight))}</span></div><div><span class="detail-label">Flight fare · ${fareProduct(flight).baggage} included</span><span class="detail-value">${money(leg.total)}</span></div></div>${leg.passengers ? passengerTable(leg.passengers,false,true) : ''}</section>`;
}
function paymentPanelHTML() {
  const banks = Object.entries(state.config.payment_banks);
  const methods = Object.entries(state.config.payment_methods);
  return `<section class="demo-payment" aria-labelledby="payment-heading"><h3 id="payment-heading">Choose a payment method</h3><p class="muted">Fictional banks · Demonstration payment only</p><label for="payment-bank">Bank</label><select id="payment-bank" required><option value="">Choose a demo bank</option>${banks.map(([id,name])=>`<option value="${id}" ${state.paymentSelection?.bank===id ? 'selected' : ''}>${escapeHTML(name)}</option>`).join('')}</select><fieldset class="payment-methods"><legend>Payment method</legend>${methods.map(([id,name])=>`<label><input type="radio" name="payment-method" value="${id}" ${state.paymentSelection?.method===id ? 'checked' : ''} ${state.paymentSelection?.bank ? '' : 'disabled'}><span>${escapeHTML(name)}</span></label>`).join('')}</fieldset><div id="payment-demo-details" class="payment-demo-details" aria-live="polite"></div><p class="payment-note">No real card number, banking password or OTP is requested. Python creates a local simulated transaction when you confirm.</p></section>`;
}
function updatePaymentSelection() {
  const bank = $('payment-bank').value;
  document.querySelectorAll('input[name="payment-method"]').forEach(input => { input.disabled = !bank; });
  const method = document.querySelector('input[name="payment-method"]:checked')?.value || '';
  state.paymentSelection = {bank,method};
  const details = $('payment-demo-details');
  if (!bank) details.textContent = 'Select one of the four fictional banks to continue.';
  else if (!method) details.textContent = 'Debit card, credit card and net banking are available for '+state.config.payment_banks[bank]+'.';
  else {
    const example = method === 'net_banking' ? 'Demo account: DEMO-NET-0001' : method === 'debit_card' ? 'Demo debit card: •••• 4242' : 'Demo credit card: •••• 1111';
    details.innerHTML = `<strong>${escapeHTML(state.config.payment_banks[bank])} · ${escapeHTML(state.config.payment_methods[method])}</strong><span>${example}</span><span>Payment amount: ${money(state.quote.total)}</span>`;
  }
  $('confirm-booking').disabled = !bank || !method;
}

async function showReview(event) {
  event.preventDefault();
  if (!seatsReady() || !state.quote || !validPassenger()) return;
  $("review-button").disabled = true;
  try {
    state.quote = await api('/api/quote', journeyFields());
    $("review-details").innerHTML = state.quote.legs.map(reviewLegHTML).join('') + `<div class="detail-grid"><div><span class="detail-label">Passenger</span><span class="detail-value">${escapeHTML(partySummary())}</span></div><div><span class="detail-label">Additional checked baggage</span><span class="detail-value">${state.baggage} kg per adult/child ${state.tripType === 'round_trip' ? 'per flight' : ''}</span></div><div><span class="detail-label">Trip type</span><span class="detail-value">${state.tripType === 'round_trip' ? 'Round trip' : 'One way'} · ${escapeHTML(partySummary())}</span></div></div>`;
    $("review-fare").innerHTML = `<h2>${state.tripType === 'round_trip' ? 'Both flights, one total' : 'Your fare summary'}</h2>${fareHTML(state.quote)}${paymentPanelHTML()}<button class="button primary full-width" id="confirm-booking" disabled>Simulate payment & book</button><p class="payment-note">No money collected. Payment is simulated.</p>`;
    updatePaymentSelection();
    navigate('review');
  } catch(error) { notice(error.message); }
  finally { paintQuote(); }
}

function confirmDialog(title, description, confirmLabel = "Confirm") {
  $("dialog-title").textContent = title;
  $("dialog-description").textContent = description;
  $("dialog-confirm").textContent = confirmLabel;
  const dialog = $("confirm-dialog");
  dialog.returnValue = "";
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "confirm"), {once: true});
    dialog.showModal();
    // Give the safe/back action initial focus.
    $("dialog-cancel").focus();
  });
}

async function confirmBooking() {
  if (state.submitting || state.view !== "review" || !state.paymentSelection?.bank || !state.paymentSelection?.method) return;
  state.submitting = true;
  const button = $("confirm-booking");
  button.disabled = true;
  try {
    const accepted = await confirmDialog("Ready for your next chapter?",
      `${state.passengers.map(p=>p.name).join(", ")}\n${state.quote.legs.map((leg,index) => `${index ? "Return" : "Outbound"}: ${leg.flight.number} · ${dateText(leg.flight.travel_date)} · Seats ${(leg.seats || [leg.seat]).join(", ")}`).join("\n")}\n${state.baggage} kg extra baggage per adult/child per flight\nPayment: ${state.config.payment_banks[state.paymentSelection.bank]} · ${state.config.payment_methods[state.paymentSelection.method]}\nTotal: ${money(state.quote.total)}\n\nPayment is simulated.`, "Confirm booking");
    if (!accepted) return;
    button.textContent = "Saving booking…";
    const result = await api("/api/bookings", {...journeyFields(), passenger: $("passenger-name").value, payment: state.paymentSelection});
    state.booking = result.booking;
    state.paymentSelection = null;
    state.passengers.forEach(p => { p.name = ""; p.seat = p.return_seat = null; });
    $("baggage").value = "0";
    state.baggage = 0;
    state.flight = state.returnFlight = null;
    state.seat = state.returnSeat = null;
    state.quote = null;
    renderTicket(true);
    if (result.warning) notice(result.warning);
    else $("notice").hidden = true;
  } catch (error) { notice(error.message); }
  finally { state.submitting = false; button.disabled = false; button.textContent = "Simulate payment & book"; }
}

async function showTrips() {
  navigate("trips");
  $("bookings-list").innerHTML = `<div class="panel empty-state"><p>Loading your journeys…</p></div>`;
  try {
    const result = await api("/api/bookings");
    $("bookings-list").innerHTML = result.bookings.length ? result.bookings.map((booking) => `
      <article class="panel trip-card"><div><h2>${escapeHTML(city(booking.flight.origin))} to ${escapeHTML(city(booking.flight.destination))}${booking.return_flight ? " and back" : ""}</h2><p>${escapeHTML(booking.passenger)}${booking.passengers ? " · "+booking.passengers.length+" passengers" : ""} · ${escapeHTML(dateText(booking.flight.travel_date))} · Outbound seat ${escapeHTML(booking.seat)}${booking.return_flight ? " · Return " + escapeHTML(dateText(booking.return_flight.travel_date)) + " · Seat " + escapeHTML(booking.return_seat) : ""}</p><p>Reference <strong>${escapeHTML(booking.reference)}</strong></p></div><div class="trip-right"><span class="booking-status ${booking.status === "CANCELLED" ? "cancelled" : ""}">${escapeHTML(booking.status)}</span><button class="button secondary" data-booking="${escapeHTML(booking.reference)}">View ticket</button></div></article>`).join("") :
      `<div class="panel empty-state">${icon("ticket")}<h2>Your next chapter is waiting.</h2><p>No bookings yet. Find a flight and make your first journey yours.</p><button class="button primary" data-nav="home">Find a flight</button></div>`;
  } catch (error) {
    $("bookings-list").innerHTML = `<div class="panel empty-state"><h2>Could not load your trips.</h2><p>Check that the Python server is running, then click Refresh list.</p></div>`;
    notice(error.message);
  }
}

async function openBooking(reference) {
  try {
    const result = await api("/api/bookings/" + encodeURIComponent(reference.trim().toUpperCase()));
    state.booking = result.booking;
    renderTicket(false);
    $("notice").hidden = true;
  } catch (error) { notice(error.message); }
}

function bookingRefund(booking) {
  if (booking.passengers) return [booking.flight,booking.return_flight].filter(Boolean).reduce((sum,flight,index) => {
    const total = booking.passengers.reduce((amount,p) => amount + (p.kind === 'infant' ? Math.floor(flight.base_fare/10) : flight.base_fare + Number(state.config.baggage_prices[booking.baggage_kg])),0);
    return sum + Math.floor(total * fareProduct(flight).refund_percent / 100);
  },0);
  const count = booking.return_flight ? 2 : 1;
  return [booking.flight,booking.return_flight].filter(Boolean).reduce((sum,flight) => {
    const fee = flight.fare_family && flight.fare_family !== 'standard' ? 0 : ((Number((flight === booking.flight ? booking.seat : booking.return_seat).slice(0,-1)) <= 2 ? 75000 : 0) + ('AF'.includes((flight === booking.flight ? booking.seat : booking.return_seat).slice(-1)) ? 35000 : 0));
    return sum + Math.floor((flight.base_fare + fee + booking.baggage_fee / count) * fareProduct(flight).refund_percent / 100);
  },0);
}
async function renderTicket(justBooked = false) {
  const booking = state.booking;
  $("ticket-heading").textContent = "Your electronic ticket receipt";
  $("ticket-subtitle").textContent = booking.status === 'CANCELLED' ? 'Cancelled receipt · All journey seats have been released.' : 'Your saved passengers and flights, in one receipt.';
  $("ticket-content").innerHTML = '<div class="panel">Preparing your receipt…</div>';
  navigate('ticket');
  try {
    const receipt = await api('/api/bookings/' + encodeURIComponent(booking.reference) + '/receipt');
    if (state.booking?.reference !== booking.reference || state.booking.status !== booking.status || state.view !== 'ticket') return;
    $("ticket-content").innerHTML = `<div class="receipt-actions"><a class="button primary" id="download-ticket" href="/api/bookings/${encodeURIComponent(booking.reference)}/ticket.pdf" download>${icon('download')}Download e-ticket PDF</a><button class="button secondary" id="print-receipt">Print receipt</button><button class="button danger" id="cancel-booking" ${booking.status === 'CANCELLED' ? 'disabled' : ''}>${booking.status === 'CANCELLED' ? 'Booking cancelled' : 'Cancel booking'}</button></div>${receipt.html}`;
  } catch (error) {
    $("ticket-content").innerHTML = '<div class="panel">Could not load the receipt. Open My trips and try again.</div>';
    notice(error.message);
  }
}

async function cancelBooking() {
  if (state.submitting || !state.booking || state.booking.status !== "CONFIRMED") return;
  state.submitting = true;
  const button = $("cancel-booking");
  button.disabled = true;
  try {
    const accepted = await confirmDialog("Change of plans?",
      `Cancel booking ${state.booking.reference} for ${state.booking.passenger}?\n\nAll seats in this journey will be released.\nSimulated refund under your fare rules: ${money(bookingRefund(state.booking))}.`, "Cancel booking");
    if (!accepted) return;
    const result = await api("/api/bookings/" + encodeURIComponent(state.booking.reference) + "/cancel", {});
    state.booking = result.booking;
    renderTicket(false);
    notice(result.warning || `Booking cancelled. All journey seats are released. Simulated refund: ${money(state.booking.refund_amount ?? bookingRefund(state.booking))}.`, !result.warning);
  } catch (error) { notice(error.message); }
  finally { state.submitting = false; if (button.isConnected && state.booking.status === "CONFIRMED") button.disabled = false; }
}

// Native selects store the airport codes; searchable comboboxes display rich rows.
function syncAirportFields() {
  for (const id of ['origin', 'destination']) {
    const code = $(id).value;
    $(id+'-search').value = `${city(code)} (${code})`;
  }
}
function closeAirportLists() {
  for (const id of ['origin','destination']) {
    $(id+'-options').hidden = true;
    $(id+'-search').setAttribute('aria-expanded','false');
    $(id+'-search').removeAttribute('aria-activedescendant');
  }
  if (state.config) syncAirportFields();
}
function setupAirportPicker(id) {
  const input = $(id+'-search'), list = $(id+'-options');
  let active = -1;
  function highlight(index) {
    const options = [...list.querySelectorAll('[role="option"]')];
    active = options.length ? (index + options.length) % options.length : -1;
    options.forEach((option,i) => option.setAttribute('aria-selected',String(i===active)));
    if (active >= 0) {
      input.setAttribute('aria-activedescendant',options[active].id);
      options[active].scrollIntoView({block:'nearest'});
    }
  }
  function show(query='') {
    active = -1;
    input.removeAttribute('aria-activedescendant');
    const term = query.trim().toLowerCase();
    const entries = Object.entries(state.config.airport_details).filter(([code,a]) =>
      `${code} ${a.city} ${a.name} ${a.country}`.toLowerCase().includes(term));
    list.innerHTML = entries.length ? entries.map(([code,a]) => `<button type="button" role="option" aria-selected="false" id="${id}-option-${code}" data-airport="${code}"><span><strong>${escapeHTML(a.city)} (${code})</strong><small>${escapeHTML(a.name)} · ${escapeHTML(a.country)}</small></span><span class="airport-badge">${code}</span></button>`).join('') : '<p class="airport-empty" role="status">No matching airports. Try a city or airport code.</p>';
    list.hidden = false;
    input.setAttribute('aria-expanded','true');
  }
  function choose(code) {
    $(id).value = code;
    closeAirportLists();
    input.focus();
    // Focus on an already focused input does not reopen the list.
  }
  input.addEventListener('focus',() => {
    if (!state.config) return;
    closeAirportLists(); show(); input.select();
  });
  input.addEventListener('click',() => { if (list.hidden && state.config) show(); });
  input.addEventListener('input',() => { if (state.config) show(input.value); });
  list.addEventListener('click',event => {
    const option=event.target.closest('[data-airport]');
    if (option) choose(option.dataset.airport);
  });
  // Keep focus on the combobox so mouse selection cannot cause a blur race.
  list.addEventListener('mousedown',event => event.preventDefault());
  input.addEventListener('keydown',event => {
    if (event.key === 'Escape') { event.preventDefault(); closeAirportLists(); }
    if (['ArrowDown','ArrowUp'].includes(event.key)) {
      event.preventDefault(); if (list.hidden) show();
      highlight(active + (event.key === 'ArrowDown' ? 1 : -1));
    }
    if (event.key === 'Enter' && !list.hidden) {
      event.preventDefault();
      const options = list.querySelectorAll('[data-airport]');
      if (options.length) choose(options[active < 0 ? 0 : active].dataset.airport);
    }
    if (event.key === 'Tab') closeAirportLists();
  });
}
for (const id of ['origin','destination']) setupAirportPicker(id);
document.addEventListener('click',event => {
  if (!event.target.closest('.airport-field')) closeAirportLists();
});

function routeSuggestion(destination) {
  if ($("origin").value === destination) $("origin").value = Object.keys(state.config.airports).find((code) => code !== destination);
  $("destination").value = destination;
  syncAirportFields();
  $("search-form").scrollIntoView({block: "center"});
  $("departure").focus({preventScroll: true});
}

async function initialize() {
  $("search-button").disabled = true;
  $("passenger-picker").disabled = true;
  try {
    state.config = await api("/api/config");
    document.querySelectorAll('[data-contact-phone]').forEach(link => { link.textContent=state.config.contact.phone; link.href=state.config.contact.phone_link; });
    document.querySelectorAll('[data-contact-email]').forEach(link => { link.textContent=state.config.contact.email; link.href='mailto:'+state.config.contact.email; });
    for (const id of ["origin", "destination"]) {
      $(id).replaceChildren(...Object.entries(state.config.airports).map(([code, name]) => {
        const option = document.createElement("option");
        option.value = code;
        option.textContent = name + ", " + code;
        return option;
      }));
    }
    $("origin").value = "CGK";
    $("destination").value = "DPS";
    syncAirportFields();
    $("departure").min = state.config.min_date;
    $("departure").max = state.config.max_date;
    $("departure").value = state.config.default_date;
    $("return-date").max = state.config.max_date;
    updateWeekday();
    setTripType();
    $("search-button").disabled = false;
    $("passenger-picker").disabled = false;
  } catch (error) { notice(error.message + " Refresh this page after restarting Python."); }
}

// Event handlers are attached in JavaScript, not inline HTML attributes.
document.addEventListener("click", (event) => {
  if (event.target.closest("[data-change-search]")) home();
  const nav = event.target.closest("[data-nav]");
  if (nav) {
    $("notice").hidden = true;
    if (nav.dataset.nav === "trips") showTrips();
    else if (nav.dataset.nav === "help") navigate("help");
    else home();
  }
  const flight = event.target.closest("[data-select-flight]");
  if (flight) chooseFlight(Number(flight.dataset.selectFlight), flight.dataset.flightLeg, flight.dataset.fareFamily);
  const expand = event.target.closest('[data-expand-fares]');
  if (expand) {
    const leg = expand.dataset.flightLeg, index = Number(expand.dataset.expandFares), cabin = expand.dataset.fareCabin;
    state.expandedFares ||= {};
    const previous = state.expandedFares[leg];
    state.expandedFares[leg] = previous?.index === index && previous.cabin === cabin ? null : {index,cabin};
    renderResults();
    document.getElementById(`fare-toggle-${leg}-${index}-${cabin}`).focus({preventScroll:true});
  }
  const more = event.target.closest('[data-fare-details]');
  if (more) openFareDetails(Number(more.dataset.fareDetails),more.dataset.flightLeg,more.dataset.fareCabin);
  if (event.target.closest("#continue-to-seats")) { state.seatLeg = "outbound"; showSeats(); }
  const legTab = event.target.closest("[data-seat-leg]");
  if (legTab) { state.seatLeg = legTab.dataset.seatLeg; updateSeatLeg(); }
  const seat = event.target.closest("[data-seat]");
  if (seat && !seat.disabled) selectSeat(seat.dataset.seat);
  const booking = event.target.closest("[data-booking]");
  if (booking) openBooking(booking.dataset.booking);
  const route = event.target.closest("[data-route]");
  if (route) routeSuggestion(route.dataset.route);
  if (event.target.closest("#confirm-booking")) confirmBooking();
  if (event.target.closest("#cancel-booking")) cancelBooking();
  if (event.target.closest("#print-receipt")) window.print();
});
$("search-form").addEventListener("submit", searchFlights);
$("departure").addEventListener("change", () => { updateWeekday(); updateReturnDate(); });
$("return-date").addEventListener("change", () => { $("return-weekday").textContent = dateText($("return-date").value); });
document.querySelectorAll('input[name="trip-type"]').forEach(input => input.addEventListener("change", setTripType));
$("swap-airports").addEventListener("click", () => {
  const origin = $("origin").value;
  $("origin").value = $("destination").value;
  $("destination").value = origin;
  syncAirportFields();
});
$("passenger-fields").addEventListener("input", event => {
  if (!event.target.matches('[data-passenger-name]')) return;
  state.passengers[Number(event.target.dataset.passengerName)].name = event.target.value;
  renderSeatPassengerPicker();
  paintQuote();
});
$("seat-passenger").addEventListener("change", () => { state.activePassenger = Number($("seat-passenger").value); updateSeatLeg(); });
$("passenger-picker").addEventListener("click", openPassengerPicker);
$("reset-passengers").addEventListener("click", () => { passengerDraft = {adults:1,children:0,infants:0}; document.querySelector('input[name="cabin-preference"][value="Economy"]').checked = true; updatePassengerCounters(); });
$("apply-passengers").addEventListener("click", applyPassengers);
$("passengers-dialog").addEventListener("click", event => {
  const button = event.target.closest('[data-passenger-kind]');
  if (!button || button.disabled) return;
  passengerDraft[button.dataset.passengerKind] += Number(button.dataset.step);
  updatePassengerCounters();
});
$("results-cabin").addEventListener("change", () => { state.expandedFares = {}; renderResults(); });
$("baggage").addEventListener("change", () => { state.baggage = Number($("baggage").value); requestQuote(); });
$("passenger-form").addEventListener("submit", event => {
  if ($('view-seats').dataset.stage === 'passengers') {
    event.preventDefault();
    if (validPassenger()) { setPassengerStage('seats'); navigate('seats'); }
  } else showReview(event);
});
$("continue-passengers").addEventListener("click", () => { if (validPassenger()) { setPassengerStage('seats'); navigate('seats'); } });
$("edit-passenger-names").addEventListener("click", () => { setPassengerStage('passengers'); navigate('seats'); });
$("change-search").addEventListener("click", home);
$("back-to-results").addEventListener("click", () => { renderResults(); navigate("results"); });
$("edit-details").addEventListener("click", () => showSeats("seats"));
$("ticket-back").addEventListener("click", showTrips);
$("refresh-trips").addEventListener("click", showTrips);
$("lookup-form").addEventListener("submit", (event) => { event.preventDefault(); openBooking($("booking-reference").value); });
$("dismiss-notice").addEventListener("click", () => { $("notice").hidden = true; });
initialize();

// Rotate the three full-width banners every seven seconds.
// Manual navigation restarts the timer; pause also works for keyboard users.
(function setupOffers() {
  const track = $("promo-track");
  const slides = [...track.children];
  const dots = [...document.querySelectorAll("[data-promo]")];
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let index = 0;
  let paused = reducedMotion.matches;
  let timer;
  function show(next) {
    index = (next + slides.length) % slides.length;
    track.style.transform = `translateX(-${index * 100}%)`;
    slides.forEach((slide, number) => {
      slide.setAttribute("aria-hidden", String(number !== index));
      slide.inert = number !== index;
    });
    dots.forEach((dot, number) => dot.setAttribute("aria-current", String(number === index)));
  }
  function schedule() {
    clearInterval(timer);
    if (!paused && !document.hidden) timer = setInterval(() => {
      if (!$("view-home").hidden) show(index + 1);
    }, 7000);
    $("promo-pause").textContent = paused ? "Play slideshow" : "Pause slideshow";
    $("promo-pause").setAttribute("aria-label", paused ? "Play offer slideshow" : "Pause offer slideshow");
  }
  function choose(next) { show(next); schedule(); }
  $("promo-prev").addEventListener("click", () => choose(index - 1));
  $("promo-next").addEventListener("click", () => choose(index + 1));
  dots.forEach(dot => dot.addEventListener("click", () => choose(Number(dot.dataset.promo))));
  $("promo-pause").addEventListener("click", () => { paused = !paused; schedule(); });
  document.addEventListener("visibilitychange", schedule);
  reducedMotion.addEventListener("change", () => { paused = reducedMotion.matches; schedule(); });
  show(0);
  schedule();
})();

// Payment controls are rebuilt with the review summary, so use one delegated handler.
document.addEventListener('change', event => {
  if (event.target.matches('#payment-bank, input[name="payment-method"]')) updatePaymentSelection();
});
