
const $ = id => document.getElementById(id);

const DEMO_DATE = '2026-12-11';

const map = L.map('map').setView([33.5731, -7.5898], 12);

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors'
}).addTo(map);

const routeLayer = L.layerGroup().addTo(map);
const stopsLayer = L.layerGroup().addTo(map);

let selectedStopMarker = null;

async function api(url) {
    const response = await fetch(url);

    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
}

// DATE DEFAULTS

function setDateDefaults() {
    $('period').value = DEMO_DATE;
    $('history-period').value = DEMO_DATE;
    $('stops-period').value = DEMO_DATE;
}

// VEHICLES

async function loadVehicles() {
    const data = await api('/api/vehicles');

    ['vehicle-select', 'history-vehicle'].forEach(id => {
        const select = $(id);

        select.innerHTML =
            '<option value="">Sélectionner un véhicule</option>';

        data.vehicles.forEach(vehicle => {
            const option = document.createElement('option');

            // ID utilisé pour les requêtes GPS
            option.value = vehicle.vehicle_id;

            // Nom complet affiché
            option.textContent =
                `${vehicle.vehicle_name} (${vehicle.vehicle_id})`;

            select.appendChild(option);
        });
    });

    if (data.vehicles.length) {
        $('vehicle-select').value = data.vehicles[0].vehicle_id;
        $('history-vehicle').value = data.vehicles[0].vehicle_id;
    }
}

// STATISTICS

async function loadStats() {
    const period = $('period').value;

    const data = await api(`/api/stats?period=${period}`);

    $('total-vehicles').textContent = data.total_vehicles;

    $('total-positions').textContent =
        data.total_positions.toLocaleString('fr-FR');

    $('active-vehicles').textContent = data.active_vehicles;

    $('total-stops').textContent = data.total_stops;
}

// GPS TRACKING

async function loadTracking() {
    const vehicle = $('vehicle-select').value;
    const vehicleName =
        $('vehicle-select').selectedOptions[0]?.textContent || vehicle;

    const period = $('period').value;

    if (!vehicle || !period) {
        alert('Sélectionnez un véhicule et une date.');
        return;
    }

    try {
        const data = await api(
            `/api/vehicles/${encodeURIComponent(vehicle)}/positions?period=${period}`
        );

        routeLayer.clearLayers();

        const points = data.positions.map(p => [
            Number(p.latitude),
            Number(p.longitude)
        ]);

        if (!points.length) {
            alert('Aucune position trouvée.');
            return;
        }

        L.polyline(points, {
            color: '#2563eb',
            weight: 5
        }).addTo(routeLayer);

        L.marker(points[0])
            .bindPopup(`<b>${vehicleName}</b><br>Départ`)
            .addTo(routeLayer);

        L.marker(points[points.length - 1])
            .bindPopup(`<b>${vehicleName}</b><br>Dernière position`)
            .addTo(routeLayer);

        map.invalidateSize();

        map.fitBounds(L.latLngBounds(points), {
            padding: [30, 30]
        });

    } catch (error) {
        console.error(error);
        alert('Erreur trajet: ' + error.message);
    }
}

// RESET MAP

function resetMap() {
    routeLayer.clearLayers();
    stopsLayer.clearLayers();

    selectedStopMarker = null;

    map.closePopup();
    map.setView([33.5731, -7.5898], 12);
}

// HISTORY

async function loadHistory() {
    const vehicle = $('history-vehicle').value;
    const period = $('history-period').value;
    const tbody = $('history-table');

    if (!vehicle || !period) {
        alert('Sélectionnez un véhicule et une date.');
        return;
    }

    tbody.innerHTML = '';

    try {
        const data = await api(
            `/api/vehicles/${encodeURIComponent(vehicle)}/positions?period=${period}`
        );

        if (!data.positions.length) {
            tbody.innerHTML =
                '<tr><td colspan="5">Aucune position trouvée.</td></tr>';
            return;
        }

        data.positions.forEach(p => {
            const tr = document.createElement('tr');

            const values = [
                new Date(p.recorded_at).toLocaleString('fr-FR'),
                Number(p.latitude).toFixed(6),
                Number(p.longitude).toFixed(6),
                `${p.speed} km/h`
            ];

            values.forEach(value => {
                const td = document.createElement('td');
                td.textContent = value;
                tr.appendChild(td);
            });

            const status = document.createElement('td');

            status.textContent = p.is_moving
                ? 'En mouvement'
                : 'Arrêté';

            status.className = p.is_moving
                ? 'status-moving'
                : 'status-stopped';

            tr.appendChild(status);
            tbody.appendChild(tr);
        });

    } catch (error) {
        console.error(error);

        tbody.innerHTML =
            '<tr><td colspan="5">Erreur de chargement.</td></tr>';
    }
}

// SHOW STOP ON MAP

function showStopOnMap(stop) {
    const lat = Number(stop.latitude);
    const lon = Number(stop.longitude);

    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
        alert('Coordonnées GPS indisponibles.');
        return;
    }

    const position = [lat, lon];

    map.invalidateSize();
    map.setView(position, 17);

    if (selectedStopMarker) {
        map.removeLayer(selectedStopMarker);
    }

    selectedStopMarker = L.circleMarker(position, {
        radius: 12,
        color: '#991b1b',
        weight: 3,
        fillColor: '#ef4444',
        fillOpacity: 0.9
    }).addTo(map);

    const start = new Date(stop.start).toLocaleTimeString('fr-FR');
    const end = new Date(stop.end).toLocaleTimeString('fr-FR');

    const vehicleName = stop.vehicle_name || stop.vehicle_id;

    selectedStopMarker.bindPopup(`
        <b>${vehicleName}</b><br>
        ID : ${stop.vehicle_id}<br>
        Début : ${start}<br>
        Fin : ${end}<br>
        Durée : ${stop.duration_minutes} minutes
    `).openPopup();

    $('tracking').scrollIntoView({
        behavior: 'smooth',
        block: 'start'
    });
}

// PROLONGED STOPS

async function loadStops() {
    const period = $('stops-period').value;
    const threshold = Number($('threshold').value);
    const tbody = $('stops-table');

    if (!period || threshold < 1) {
        alert('Vérifiez la date et la durée.');
        return;
    }

    stopsLayer.clearLayers();
    selectedStopMarker = null;
    tbody.innerHTML = '';

    try {
        const data = await api(
            `/api/stops?period=${period}&threshold_minutes=${threshold}`
        );

        $('total-stops').textContent = data.total_stops;

        if (!data.stops.length) {
            tbody.innerHTML =
                '<tr><td colspan="5">Aucun arrêt prolongé détecté.</td></tr>';
            return;
        }

        data.stops.forEach(stop => {
            const tr = document.createElement('tr');

            const vehicleName = stop.vehicle_name || stop.vehicle_id;

            const values = [
                `${vehicleName} (${stop.vehicle_id})`,
                new Date(stop.start).toLocaleTimeString('fr-FR'),
                new Date(stop.end).toLocaleTimeString('fr-FR'),
                `${stop.duration_minutes} min`
            ];

            values.forEach(value => {
                const td = document.createElement('td');
                td.textContent = value;
                tr.appendChild(td);
            });

            const location = document.createElement('td');
            const button = document.createElement('button');

            button.type = 'button';
            button.textContent = 'Voir sur carte';

            button.addEventListener('click', () => {
                showStopOnMap(stop);
            });

            location.appendChild(button);
            tr.appendChild(location);
            tbody.appendChild(tr);

            const marker = L.circleMarker(
                [Number(stop.latitude), Number(stop.longitude)],
                {
                    radius: 8,
                    color: '#dc2626',
                    fillColor: '#ef4444',
                    fillOpacity: 0.8
                }
            );

            marker.bindPopup(`
                <b>${vehicleName}</b><br>
                ID : ${stop.vehicle_id}<br>
                Durée : ${stop.duration_minutes} minutes
            `);

            marker.addTo(stopsLayer);

            marker.on('click', () => {
                if (selectedStopMarker) {
                    map.removeLayer(selectedStopMarker);
                }

                selectedStopMarker = marker;
            });
        });

    } catch (error) {
        console.error(error);

        tbody.innerHTML =
            '<tr><td colspan="5">Erreur de détection des arrêts.</td></tr>';

        alert('Erreur: ' + error.message);
    }
}

// EVENTS

$('load-route').addEventListener('click', loadTracking);

$('reset-map').addEventListener('click', resetMap);

$('load-history').addEventListener('click', loadHistory);

$('load-stops').addEventListener('click', loadStops);

$('period').addEventListener('change', async () => {
    try {
        await loadStats();
    } catch (error) {
        console.error(error);
    }
});

// INITIALIZATION

async function initDashboard() {
    setDateDefaults();

    try {
        await loadVehicles();
        await loadStats();
        await loadTracking();
        await loadHistory();
        await loadStops();

    } catch (error) {
        console.error('Dashboard initialization:', error);

        alert('Erreur de connexion au serveur ou à Cassandra.');
    }
}

initDashboard();
