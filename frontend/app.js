document.addEventListener("DOMContentLoaded", () => {
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const loading = document.getElementById("loading");
    const resultSection = document.getElementById("result-section");
    const markdownOutput = document.getElementById("markdown-output");
    const htmlPreview = document.getElementById("html-preview");
    const copyBtn = document.getElementById("copy-btn");
    const downloadBtn = document.getElementById("download-btn");

    let currentJobId = null;
    let currentFilename = null;

    // Drag and drop events
    ["dragenter", "dragover", "dragleave", "drop"].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ["dragenter", "dragover"].forEach(eventName => {
        dropZone.addEventListener(eventName, () => {
            dropZone.classList.add("dragover");
        }, false);
    });

    ["dragleave", "drop"].forEach(eventName => {
        dropZone.addEventListener(eventName, () => {
            dropZone.classList.remove("dragover");
        }, false);
    });

    dropZone.addEventListener("drop", (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        handleFiles(files);
    });

    dropZone.addEventListener("click", () => {
        fileInput.click();
    });

    fileInput.addEventListener("change", function() {
        handleFiles(this.files);
    });

    function handleFiles(files) {
        if (files.length === 0) return;
        
        const file = files[0];
        currentFilename = file.name;
        
        // Basic validation
        const validExtensions = [".pdf", ".docx", ".pptx"];
        const ext = file.name.substring(file.name.lastIndexOf(".")).toLowerCase();
        
        if (!validExtensions.includes(ext)) {
            alert("Unsupported file type. Please upload a PDF, DOCX, or PPTX file.");
            return;
        }

        if (file.size > 50 * 1024 * 1024) {
            alert("File is too large. Maximum size is 50MB.");
            return;
        }

        uploadFile(file);
    }

    async function uploadFile(file) {
        const formData = new FormData();
        formData.append("file", file);

        dropZone.classList.add("hidden");
        loading.classList.remove("hidden");
        resultSection.classList.add("hidden");

        try {
            const response = await fetch("http://localhost:8000/api/convert", {
                method: "POST",
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || "Conversion failed");
            }

            const data = await response.json();
            
            currentJobId = data.job_id;
            markdownOutput.value = data.markdown;
            
            // Simple markdown render for preview
            htmlPreview.innerHTML = marked.parse(data.markdown);

            loading.classList.add("hidden");
            resultSection.classList.remove("hidden");

        } catch (error) {
            console.error("Error:", error);
            alert("An error occurred during conversion: " + error.message);
            dropZone.classList.remove("hidden");
            loading.classList.add("hidden");
        }
    }

    copyBtn.addEventListener("click", () => {
        markdownOutput.select();
        document.execCommand("copy");
        
        const originalText = copyBtn.innerText;
        copyBtn.innerText = "Copied!";
        setTimeout(() => {
            copyBtn.innerText = originalText;
        }, 2000);
    });

    downloadBtn.addEventListener("click", () => {
        if (currentJobId) {
            window.location.href = `http://localhost:8000/api/download/${currentJobId}`;
        }
    });
});
