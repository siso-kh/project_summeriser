// Should be captured: Exported variable
export const API_ENDPOINT = "https://api.example.com/v1";

// Should be captured: Variable assigned to an arrow function
const initializeApp = (config) => {
    console.log("Starting app with config", config);
};

class AuthManager {
    constructor() {
        this.isAuthenticated = false;
    }

    // Should be captured: Method definition
    login(username, password) {
        this.isAuthenticated = true;
    }
}

// Should be captured: Standard function declaration
function calculateMetrics(data) {
    return data.length * 100;
}