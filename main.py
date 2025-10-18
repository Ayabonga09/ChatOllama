from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import json
import os
import requests

app = FastAPI(title="AI Venue Conflict Detector", version="1.0.0")
app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)
DATA_PATH = os.path.join(os.path.dirname(__file__), 'sample_data', 'bookings.sample.json')

# Endpoint to fetch all available venues from bookings.sample.json
@app.get('/venues/all')
def get_all_venues():
  try:
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
      data = json.load(f)
    bookings = data.get('predictions', [])
    venues = sorted(set(b.get('Venue', '').strip() for b in bookings if b.get('Venue')))
    return JSONResponse(content={"venues": venues})
  except Exception as e:
    return JSONResponse(content={"error": str(e)}, status_code=500)

# Chat endpoint: responds according to booking.sample.json
@app.post('/chat/bookings_query')
async def chat_bookings_query(request: Request):
    body = await request.json()
    query = body.get('query', '').strip()
    try:
        with open(DATA_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        bookings = data.get('predictions', [])
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

    # Auto-describe: if no description, use title
    for b in bookings:
        if not b.get('description'):
            b['description'] = b.get('Event Name', 'No description')

    import re
    result = []
    double_bookings = []
    summary = ''
    details = []
    geo_cache = {}
    def get_geo(venue):
        if venue in geo_cache:
            return geo_cache[venue]
        url = f"https://nominatim.openstreetmap.org/search?format=json&q={venue}"
        try:
            resp = requests.get(url, headers={"User-Agent": "venue-conflicts-app"})
            if resp.ok:
                results = resp.json()
                if results:
                    geo = {"lat": results[0]["lat"], "lon": results[0]["lon"]}
                    geo_cache[venue] = geo
                    return geo
        except Exception:
            pass
        geo_cache[venue] = None
        return None

    if query:
        date_match = re.match(r'\d{4}-\d{2}-\d{2}', query)
        if date_match:
            # Group by date
            for b in bookings:
                if str(b.get('date', '')) == query or str(b.get('month', '')) in query or str(b.get('day_of_week', '')) in query:
                    result.append(b)
            # Find double bookings
            seen = {}
            for b in result:
                key = (b['Venue'].strip().lower(), b.get('date', ''), b.get('month', ''), b.get('day_of_week', ''))
                if key in seen:
                    double_bookings.append((seen[key], b))
                else:
                    seen[key] = b
            if double_bookings:
                summary = f"Double bookings detected for date {query}:"
                for pair in double_bookings:
                    details.append(f"{pair[0]['Venue']} - {pair[0]['Event Name']} & {pair[1]['Event Name']} (Same date/venue)")
            else:
                summary = f"Bookings for date {query}:"
        else:
            # Title search
            for b in bookings:
                if query.lower() in b.get('Event Name', '').lower():
                    result.append(b)
            summary = f"Bookings matching title '{query}':"
    else:
        result = bookings
        summary = "All bookings:"

    # Format details for each booking
    for b in result:
        venue = b.get('Venue', '')
        title = b.get('Event Name', '')
        desc = b.get('description', '')
        status = b.get('Predicted_Status', '')
        month = b.get('month', '')
        day = b.get('day_of_week', '')
        geo = get_geo(venue)
        geo_str = f"Lat: {geo['lat']}, Lon: {geo['lon']}" if geo else "Location unknown"
        details.append(f"Title: {title}\nVenue: {venue} ({geo_str})\nStatus: {status}\nDate: Month {month}, Day {day}\nDescription: {desc}\n---")

    response_str = summary + '\n' + '\n'.join(details)
    return JSONResponse(content={"response": response_str, "bookings": result})
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import json
import asyncio
from typing import Optional

app = FastAPI(title="OLLAMA Event Booking Assistant", version="1.0.0")

# Pydantic models for request/response
class ChatRequest(BaseModel):
    message: str
    context: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    status: str

# OLLAMA API configuration
OLLAMA_BASE_URL = "http://localhost:11434"
MODEL_NAME = "mistral:7b-instruct"

# Load the system context from your files
def load_system_context():
    try:
        with open("promp.txt", "r", encoding="utf-8") as f:
            system_prompt = f.read()
        with open("data_summary.md", "r", encoding="sutf-8") as f:
            data_summary = f.read()
        return f"{system_prompt}\n\n{data_summary}"
    except FileNotFoundError:
        return "You are an assistant specialized in event booking data analysis."

SYSTEM_CONTEXT = load_system_context()

async def call_ollama(prompt: str, context: str = None) -> str:
    """Call OLLAMA API with the given prompt and context"""
    try:
        # Prepare the full prompt with context
        full_prompt = f"{SYSTEM_CONTEXT}\n\nUser: {prompt}\nAssistant:"
        
        if context:
            full_prompt = f"{SYSTEM_CONTEXT}\n\nPrevious Context: {context}\n\nUser: {prompt}\nAssistant:"
        
        # Call OLLAMA generate endpoint
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": MODEL_NAME,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 1000
                }
            },
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            return result.get("response", "No response generated")
        else:
            return f"Error: OLLAMA API returned status {response.status_code}"
            
    except requests.exceptions.RequestException as e:
        return f"Error connecting to OLLAMA: {str(e)}"
    except Exception as e:
        return f"Unexpected error: {str(e)}"

@main.get("/", response_class=HTMLResponse)
async def get_main_page():
    """Serve the main HTML page"""
    html_content = """

<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>OLLAMA Event Booking Assistant</title>
  
  <!-- ✅ Leaflet CSS for Map -->
  <link
    rel="stylesheet"
    href="https://unpkg.com/leaflet@1.9.3/dist/leaflet.css"
  />
  <script src="https://unpkg.com/leaflet@1.9.3/dist/leaflet.js"></script>

  <style>
    /* your existing styles ... */
    /* Add below your existing styles */

    #map {
      height: 400px;
      width: 100%;
      border-radius: 15px;
      margin-bottom: 30px;
      border: 2px solid #e0e0e0;
    }
  </style>
</head>
<body>
  <div class="container">

    <!-- ✅ New Booking Map Section -->
    <div class="header">
      <h2>📍 Booking Locations Map</h2>
      <p>View all event bookings geographically</p>
    </div>
    <div id="map"></div>

    <!-- Existing Chat Section -->
    <div class="header">
      <h1>🎯 OLLAMA Event Booking Assistant</h1>
      <p>Ask me about your event booking data, patterns, and predictions!</p>
    </div>

    <div class="chat-container" id="chatContainer">
      <div class="message bot-message">
        <strong>Assistant:</strong> Hello! I'm your Event Booking Assistant powered by OLLAMA...
      </div>
    </div>

    <div class="input-container">
      <input type="text" class="message-input" id="messageInput" placeholder="Ask about booking patterns..." maxlength="500">
      <button class="send-button" id="sendButton" onclick="sendMessage()">Send</button>
    </div>

    <div class="suggestions">
      <div class="suggestion-chip" onclick="sendSuggestion('What are the most popular venues in our booking data?')">Popular Venues</div>
      <div class="suggestion-chip" onclick="sendSuggestion('Which events have the highest success rates?')">Success Rates</div>
      <div class="suggestion-chip" onclick="sendSuggestion('What booking patterns do you see for Sunday Services?')">Sunday Patterns</div>
      <div class="suggestion-chip" onclick="sendSuggestion('How can we optimize our event scheduling?')">Optimization Tips</div>
    </div>

    <div class="status-indicator" id="statusIndicator">
      Status: <span class="connected">Connected to OLLAMA</span>
    </div>
  </div>

  <script>
    let isProcessing = false;

    function addMessage(message, isUser = false) {
      const chatContainer = document.getElementById('chatContainer');
      const messageDiv = document.createElement('div');
      messageDiv.className = `message ${isUser ? 'user-message' : 'bot-message'}`;
      messageDiv.innerHTML = `<strong>${isUser ? 'You' : 'Assistant'}:</strong> ${message}`;
      chatContainer.appendChild(messageDiv);
      chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    function setLoading(loading) {
      const sendButton = document.getElementById('sendButton');
      const statusIndicator = document.getElementById('statusIndicator');
      sendButton.innerHTML = loading ? '<div class="loading"></div>' : 'Send';
      sendButton.disabled = loading;
      statusIndicator.innerHTML = loading
        ? 'Status: <span style="color: #ffc107;">Processing...</span>'
        : 'Status: <span class="connected">Connected to OLLAMA</span>';
      isProcessing = loading;
    }

    async function sendMessage() {
      if (isProcessing) return;
      const messageInput = document.getElementById('messageInput');
      const message = messageInput.value.trim();
      if (!message) return;
      addMessage(message, true);
      messageInput.value = '';
      setLoading(true);
      try {
        const response = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message })
        });
        const data = await response.json();
        if (response.ok) {
          addMessage(data.response);
        } else {
          addMessage(`Error: ${data.detail || 'Unknown error'}`);
          document.getElementById('statusIndicator').innerHTML =
            'Status: <span class="error">Connection Error</span>';
        }
      } catch (error) {
        addMessage(`Connection error: ${error.message}`);
        document.getElementById('statusIndicator').innerHTML =
          'Status: <span class="error">Connection Failed</span>';
      } finally {
        setLoading(false);
      }
    }

    function sendSuggestion(message) {
      if (isProcessing) return;
      document.getElementById('messageInput').value = message;
      sendMessage();
    }

    document.getElementById('messageInput').addEventListener('keypress', function (e) {
      if (e.key === 'Enter' && !isProcessing) sendMessage();
    });

    window.addEventListener('load', async function () {
      try {
        const response = await fetch('/health');
        if (!response.ok) {
          document.getElementById('statusIndicator').innerHTML =
            'Status: <span class="error">OLLAMA not available</span>';
        }
      } catch (error) {
        document.getElementById('statusIndicator').innerHTML =
          'Status: <span class="error">Connection Failed</span>';
      }

      // ✅ Load Bookings on Map
      try {
        const response = await fetch("/bookings");
        const data = await response.json();
        if (data.status !== "success") return;

        const map = L.map('map').setView([0.34, 32.57], 12); // Kampala default

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
          attribution: '&copy; OpenStreetMap contributors'
        }).addTo(map);

        data.bookings.forEach(booking => {
          if (booking.latitude && booking.longitude) {
            const marker = L.marker([booking.latitude, booking.longitude]).addTo(map);
            const popupText = `<strong>${booking.event}</strong><br>${booking.venue}<br>${booking.date}`;
            marker.bindPopup(popupText);
          }
        });
      } catch (error) {
        console.error("Error loading map:", error);
      }
    });
  </script>
</body>
</html>

    """
    return HTMLResponse(content=html_content)

@main.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """Handle chat requests"""
    try:
        response = await call_ollama(request.message, request.context)
        return ChatResponse(response=response, status="success")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")

@main.get("/health")
async def health_check():
    """Check if OLLAMA is available"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            return {"status": "healthy", "ollama": "connected"}
        else:
            return {"status": "unhealthy", "ollama": "disconnected"}
    except:
        return {"status": "unhealthy", "ollama": "unreachable"}

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting OLLAMA Event Booking Assistant...")
    print("📊 Loading your booking data context...")
    print("🌐 Web interface will be available at: http://localhost:8000")
    print("🔗 Make sure OLLAMA is running on http://localhost:11434")
    uvicorn.run(app, host="0.0.0.0", port=8000)