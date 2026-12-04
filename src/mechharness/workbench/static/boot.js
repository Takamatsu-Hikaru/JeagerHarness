// Runs before the first paint so the saved appearance applies without a flash.
try { document.documentElement.dataset.theme = localStorage.getItem("workbench-theme") || "system"; }
catch { document.documentElement.dataset.theme = "system"; }
if (location.hash.startsWith("#bare")) document.documentElement.classList.add("bare");
