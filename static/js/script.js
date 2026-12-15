
document.addEventListener("DOMContentLoaded", () => {
    

    // 1. Select HTML elements
    const pdfInput = document.getElementById("pdf_file");
    const csvInput = document.getElementById("csv_file");

    const pdfName = document.getElementById("pdfName");
    const csvName = document.getElementById("csvName");

    const pdfCard = pdfInput.closest(".upload-card");
    const csvCard = csvInput.closest(".upload-card");
    const themeButton = document.getElementById("themeButton");

    themeButton.addEventListener("click", function () {
        document.body.classList.toggle("dark-theme");
    });

    const form = document.getElementById("uploadForm");
    const button = document.getElementById("generateButton");
    const buttonText = document.getElementById("buttonText");
    const buttonArrow = document.getElementById("buttonArrow");
    const loadingMessage = document.getElementById("loadingMessage");


    // 2. Display selected PDF filename
    pdfInput.addEventListener("change", () => {
        pdfName.textContent =
            pdfInput.files.length > 0
                ? pdfInput.files[0].name
                : "No file selected";
    });


    // 3. Display selected CSV filename
    csvInput.addEventListener("change", () => {
        csvName.textContent =
            csvInput.files.length > 0
                ? csvInput.files[0].name
                : "No file selected";
    });


    // 4. Drag and drop functionality
    function setupDragDrop(card, input, displayName, extension) {

        // Prevent browser from opening dropped files
        card.addEventListener("dragover", (event) => {
            event.preventDefault();
            card.classList.add("dragover");
        });

        // Remove highlight when leaving the card
        card.addEventListener("dragleave", (event) => {
            event.preventDefault();

            if (!card.contains(event.relatedTarget)) {
                card.classList.remove("dragover");
            }
        });

        // Handle dropped file
        card.addEventListener("drop", (event) => {
            event.preventDefault();
            card.classList.remove("dragover");

            const file = event.dataTransfer.files[0];

            if (!file) return;

            // Validate file extension
            if (!file.name.toLowerCase().endsWith(extension)) {
                alert(`Please upload a ${extension} file.`);
                return;
            }

            // Assign dropped file to existing input
            const dataTransfer = new DataTransfer();
            dataTransfer.items.add(file);

            input.files = dataTransfer.files;

            // Update filename
            displayName.textContent = file.name;

            // Trigger existing change event
            input.dispatchEvent(new Event("change", {
                bubbles: true
            }));
        });
    }


    // 5. Activate drag and drop for both cards
    setupDragDrop(pdfCard, pdfInput, pdfName, ".pdf");
    setupDragDrop(csvCard, csvInput, csvName, ".csv");


    // 6. Prevent accidental browser file opening outside cards
    document.addEventListener("dragover", (event) => {
        event.preventDefault();
    });

    document.addEventListener("drop", (event) => {
        event.preventDefault();
    });


    // 7. Validate and submit form
    form.addEventListener("submit", (event) => {

        if (!pdfInput.files.length || !csvInput.files.length) {
            event.preventDefault();
            alert("Please select both the PDF and CSV files.");
            return;
        }

        const pdf = pdfInput.files[0];
        const csv = csvInput.files[0];

        if (!pdf.name.toLowerCase().endsWith(".pdf")) {
            event.preventDefault();
            alert("Please select a PDF shipping-label file.");
            return;
        }

        if (!csv.name.toLowerCase().endsWith(".csv")) {
            event.preventDefault();
            alert("Please select an orders CSV file.");
            return;
        }

        // Prevent repeated clicks during processing
        // Prevent repeated clicks during processing
        button.disabled = true;
        buttonText.textContent = "Processing orders...";
        buttonArrow.hidden = true;

        // Display full-screen loading dialogue
        loadingMessage.hidden = false;

        // Record starting time
       // Estimated processing time
        let remainingTime = 10;

        // Display initial time
        const timer = document.getElementById("loadingTimer");
        timer.textContent = remainingTime;

        // Reduce the timer every second
        const countdown = setInterval(() => {

            remainingTime--;

            if (remainingTime > 0) {
                timer.textContent = remainingTime;
            } else {
                timer.parentElement.textContent = "Finalizing your files...";
                clearInterval(countdown);
            }

        }, 1000);
    });

});
