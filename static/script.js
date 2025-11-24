console.log("script.js loaded");

// --- Завантаження авто для водія ---
async function loadCarsForService(serviceId) {
    const carSelect = document.getElementById("car_id");
    if (!serviceId || !carSelect) return;

    const cars = await fetch(`/api/cars/by_service/${serviceId}`).then(r => r.json());
    carSelect.innerHTML = "<option value=''>-- Виберіть авто --</option>";
    cars.forEach(c => carSelect.innerHTML += `<option value="${c._id}">${c.plate}</option>`);
}

// --- Завантаження водіїв і диспетчерів для поїздки ---
async function loadDriversAndDispatchers(serviceId) {
    const driverSelect = document.getElementById("driver_id");
    const dispatcherSelect = document.getElementById("dispatcher_id");
    if (!serviceId || !driverSelect || !dispatcherSelect) return;

    const drivers = await fetch(`/api/drivers/by_service/${serviceId}`).then(r => r.json());
    driverSelect.innerHTML = "<option value=''>-- Виберіть водія --</option>";
    drivers.forEach(d => driverSelect.innerHTML += `<option value="${d._id}">${d.full_name}</option>`);

    const dispatchers = await fetch(`/api/dispatchers/by_service/${serviceId}`).then(r => r.json());
    dispatcherSelect.innerHTML = "<option value=''>-- Виберіть диспетчера --</option>";
    dispatchers.forEach(d => dispatcherSelect.innerHTML += `<option value="${d._id}">${d.full_name}</option>`);
}


document.addEventListener("DOMContentLoaded", () => {
    const h2 = document.querySelector("h2[data-record-name]");
    const pageName = h2 ? h2.dataset.recordName.toLowerCase() : "";

    // --- Логіка для rides ---
    if (pageName === "rides") {
        const serviceSelect = document.getElementById("service_id");
        if (serviceSelect) {
            // Підвантажити водіїв і диспетчерів при зміні сервісу
            serviceSelect.addEventListener("change", () => loadDriversAndDispatchers(serviceSelect.value));

            const initialServiceId = serviceSelect.value;
            if (initialServiceId) {
                loadDriversAndDispatchers(initialServiceId).then(() => {
                    // встановити початкові значення водія та диспетчера
                    const driverSelect = document.getElementById("driver_id");
                    const dispatcherSelect = document.getElementById("dispatcher_id");
                    const initialDriver = serviceSelect.dataset.initialDriver;
                    const initialDispatcher = serviceSelect.dataset.initialDispatcher;
                    if (initialDriver) driverSelect.value = initialDriver;
                    if (initialDispatcher) dispatcherSelect.value = initialDispatcher;
                });
            }
        }
    }

    // --- Логіка для drivers ---
    if (pageName === "drivers") {
        const serviceSelect = document.getElementById("taxi_service_id");
        if (!serviceSelect) return;

        // Підвантажити авто при завантаженні сторінки, якщо є data-initial
        const initialId = serviceSelect.value || serviceSelect.dataset.initial;
        if (initialId) loadCarsForService(initialId);

        // Підвантажити авто при зміні сервісу
        serviceSelect.addEventListener("change", () => loadCarsForService(serviceSelect.value));
    }

    let shifts = [];

    window.addShift = function() {
            const container = document.getElementById("shifts-container");
            const index = shifts.length;

            const block = document.createElement("div");
            block.classList.add("shift-block");
            block.dataset.index = index;

            block.innerHTML = `
                <label>День тижня:</label>
                <select onchange="updateShift(${index})" class="weekday">
                    <option value="0">Пн</option>
                    <option value="1">Вт</option>
                    <option value="2">Ср</option>
                    <option value="3">Чт</option>
                    <option value="4">Пт</option>
                    <option value="5">Сб</option>
                    <option value="6">Нд</option>
                </select>

                <label>Start:</label>
                <input type="time" onchange="updateShift(${index})" class="start">

                <label>End:</label>
                <input type="time" onchange="updateShift(${index})" class="end">

                <button type="button" onclick="removeShift(${index})">x</button>
                <br><br>
            `;

            container.appendChild(block);
            shifts.push({weekday: 0, start: "", end: ""});
            syncShifts();
        }

        window.updateShift = function(i) {
            const block = document.querySelector(`.shift-block[data-index="${i}"]`);
            shifts[i] = {
                weekday: parseInt(block.querySelector(".weekday").value),
                start: block.querySelector(".start").value,
                end: block.querySelector(".end").value
            };
            syncShifts();
        }

        window.removeShift = function(i) {
            shifts[i] = null;
            document.querySelector(`.shift-block[data-index="${i}"]`).remove();
            syncShifts();
        }

        function syncShifts() {
            const cleaned = shifts.filter(x => x !== null);
            document.getElementById("shifts-json").value = JSON.stringify(cleaned);
        }


        const initialShifts = document.getElementById("shifts-json")?.dataset.initialShifts;
        if (initialShifts) {
            const parsed = JSON.parse(initialShifts);
            shifts = [];

            parsed.forEach(s => {
                addShift();
                const i = shifts.length - 1;
                const block = document.querySelector(`.shift-block[data-index="${i}"]`);
                block.querySelector(".weekday").value = s.weekday;
                block.querySelector(".start").value = s.start;
                block.querySelector(".end").value = s.end;
                updateShift(i);
            });
        }
});
