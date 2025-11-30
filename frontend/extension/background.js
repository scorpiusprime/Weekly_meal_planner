// Background script to open the meal planner UI
chrome.action.onClicked.addListener((tab) => {
  // Open the meal planner UI in a new tab
  chrome.tabs.create({
    url: chrome.runtime.getURL('ui.html')
  });
});

