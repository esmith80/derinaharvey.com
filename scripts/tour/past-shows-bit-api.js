(() => {
  // -------------------------
  // Configuration
  // -------------------------

  const COUNTRY_MAP = {
    canada: "CAN",
    "united states": "USA"
  };

  const ARTIST = "Derina Harvey Band";
  const APP_ID = "917334f106a4bda4f1e090a5092fcb03";

  // -------------------------
  // Initialize
  // -------------------------

  function initialize() {
    const pastShows = document.querySelector(".past-shows");

    // Bandzoogle may execute this script before the
    // HTML widget has been added to the DOM.
    if (!pastShows) {
      return false;
    }

    // Prevent initializing the same widget twice.
    if (pastShows.dataset.initialized === "true") {
      return true;
    }

    const eventCount = pastShows.querySelector(
      "#past-shows-event-count"
    );

    const eventsContainer = pastShows.querySelector(
      "#past-shows-events-container"
    );

    // Make sure all required elements exist before
    // marking the feature as initialized.
    if (
      !eventCount ||
      !eventsContainer
    ) {
      return false;
    }

    pastShows.dataset.initialized = "true";

    let allEvents = [];

    // -------------------------
    // Load events
    // -------------------------

    async function loadEvents() {
      const artist = encodeURIComponent(ARTIST);

      const url =
        `https://rest.bandsintown.com/artists/${artist}/events` +
        `?app_id=${APP_ID}` +
        `&date=past`;

      try {
        const response = await fetch(url);

        if (!response.ok) {
          throw new Error(
            `Bandsintown returned ${response.status}`
          );
        }

        const data = await response.json();

        if (!Array.isArray(data)) {
          throw new Error(
            "Bandsintown returned unexpected data."
          );
        }

        allEvents = data;

        prepareEvents();
        render(allEvents);
      } catch (error) {
        console.warn(
          "Past shows archive failed to load:",
          error
        );

        eventCount.textContent = "";

        eventsContainer.textContent =
          "Past shows are temporarily unavailable.";
      }
    }

    // -------------------------
    // Prepare event data
    // -------------------------

    function prepareEvents() {
      allEvents.forEach((event) => {
        event.venue = event.venue || {};

        const country =
          (event.venue.country || "").toLowerCase();

        event.venue.countryCode =
          COUNTRY_MAP[country] || "";
      });

      allEvents.sort(
        (a, b) =>
          new Date(b.datetime) - new Date(a.datetime)
      );
    }

    // -------------------------
    // Render
    // -------------------------

    function render(events) {
      eventCount.textContent =
        `${events.length} show` +
        `${events.length === 1 ? "" : "s"}` +
        ` in the last 12 months`;

      if (!events.length) {
        eventsContainer.textContent =
          "No matching events.";

        return;
      }

      const rows = events
        .map((event) => {
          const date =
            new Date(
              event.datetime
            ).toLocaleDateString("en-CA", {
              year: "numeric",
              month: "short",
              day: "numeric"
            });

          const venue =
            event.venue?.name || "";

          const location = [
            event.venue?.city,
            event.venue?.region,
            event.venue?.countryCode ||
              event.venue?.country
          ]
            .filter(Boolean)
            .join(", ");

          return `
            <tr>
              <td class="date-col">${date}</td>
              <td class="venue-col">${venue}</td>
              <td class="city-col">${location}</td>
            </tr>
          `;
        })
        .join("");

      eventsContainer.innerHTML = `
        <table class="events-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Venue</th>
              <th>Location</th>
            </tr>
          </thead>
          <tbody>
            ${rows}
          </tbody>
        </table>
      `;
    }

    // -------------------------
    // Start feature
    // -------------------------

    loadEvents();

    return true;
  }

  // -------------------------
  // Bandzoogle DOM handling
  // -------------------------

  // On a normal page load, the HTML may already exist.
  if (initialize()) {
    return;
  }

  // If Bandzoogle hasn't inserted the HTML yet,
  // watch the DOM until it does.
  const observer = new MutationObserver(() => {
    if (initialize()) {
      observer.disconnect();
    }
  });

  observer.observe(document.body, {
    childList: true,
    subtree: true
  });
})();