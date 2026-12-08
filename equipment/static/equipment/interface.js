const filterOptions = document.querySelector(".filter-options");
if (filterOptions) {
  const compact = window.matchMedia("(max-width: 62rem)");
  const syncFilters = () => {
    filterOptions.open = !compact.matches || filterOptions.hasAttribute("data-errors");
  };
  syncFilters();
  compact.addEventListener("change", syncFilters);
}

document.querySelector(".form-feedback")?.focus();


const weather = document.querySelector("[data-weather-url]");
if (weather) {
  const reading = weather.querySelector(".weather-value");
  const metadata = weather.querySelector(".weather-meta");
  const time = metadata.querySelector("time");
  const celsius = new Intl.NumberFormat("ru-RU", {minimumFractionDigits: 1, maximumFractionDigits: 1});
  const moscowTime = new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow",
    hour: "2-digit",
    minute: "2-digit",
  });
  const moscowDate = new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
  let nextRequestAt = 0;

  async function loadWeather() {
    if (Date.now() < nextRequestAt) return;
    nextRequestAt = Date.now() + 60_000;

    try {
      const response = await fetch(weather.dataset.weatherUrl, {signal: AbortSignal.timeout(6000)});
      if (!response.ok) throw new Error("Weather unavailable");
      const data = await response.json();
      if (data.status === "unavailable") throw new Error("Weather unavailable");

      const validAt = new Date(data.valid_at);
      const isStale = data.status === "stale";
      time.dateTime = data.valid_at;
      time.textContent = isStale ? `Данные от ${moscowDate.format(validAt)}` : `На ${moscowTime.format(validAt)}`;
      reading.textContent = `${celsius.format(data.temperature_c)} °C`;
      metadata.hidden = false;
    } catch {
      reading.textContent = "Температура недоступна";
      metadata.hidden = true;
    }
  }

  reading.textContent = "Загрузка температуры";
  loadWeather();
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") loadWeather();
  });
}


const printButton = document.querySelector("[data-print-label]");
if (printButton) {
  const qrImage = document.querySelector(".equipment-label img");
  const showPrint = () => { printButton.hidden = false; };
  if (qrImage.complete && qrImage.naturalWidth) showPrint();
  else qrImage.addEventListener("load", showPrint, {once: true});
  printButton.addEventListener("click", () => window.print());
}
