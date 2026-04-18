# PrepAI

**PrepAI** is an AI-powered career coaching application that helps you practice conversations, analyze your resume and projects, and get personalized feedback—with full support for voice input and output.

### Git and sensitive information

**Do not commit** these to your repository:

| Excluded | Reason |
|----------|--------|
| `.env` (root and `backend/`) | Contains `OPENAI_API_KEY`, `SECRET_KEY`, and database URLs |
| `*.db` / `interview_prep.db` | Database with user accounts and data |
| `backend/uploads/` | User-uploaded resumes (may contain PII) |
| `node_modules/`, `venv/` | Dependencies (reinstall from package.json / requirements.txt) |

The project includes a **`.gitignore`** that excludes the above (plus `__pycache__`, build output, IDE files, and optional large files like `ffmpeg.exe`). Use `git status` before your first commit to confirm no `.env` or `.db` files are staged. Commit **`env.example`** (template with placeholders only), not `.env`.

### Steps to upload the full project to Git

1. **Open a terminal** and go to the project root (the folder that contains `backend`, `frontend`, and `.gitignore`):
   ```bash
   cd f:\interview-prep-app
   ```

2. **Stage everything** (`.gitignore` will keep `.env`, `*.db`, `uploads/`, `node_modules/`, etc. out):
   ```bash
   git add .
   ```

3. **Check what will be committed** — you should see backend and frontend source, README, `.gitignore`, `backend/env.example`, etc. You should **not** see `.env`, `interview_prep.db`, or `backend/uploads/`:
   ```bash
   git status
   ```

4. **Commit**:
   ```bash
   git commit -m "Initial commit: PrepAI (full app)"
   ```

5. **Create a new repository** on GitHub (or GitLab, etc.). Do **not** add a README or .gitignore there (you already have them).

6. **Add the remote** (replace `YOUR_USERNAME` and `YOUR_REPO` with your GitHub username and repo name):
   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
   ```

7. **Push** (first time):
   ```bash
   git branch -M main
   git push -u origin main
   ```

After that, use `git add .`, `git commit -m "message"`, and `git push` for future updates.

---

## Application functionality

### Authentication
- **Register** with email and password; credentials are stored securely and validated by the backend.
- **Login** returns a JWT; the frontend keeps the token and sends it on API requests so only you can access your data.
- **Protected routes**: Dashboard, Resume, Projects, Chat, Assistants, and Documents require a logged-in user; otherwise you are redirected to login.

### Dashboard
- **Overview** of your profile: total skills (from resume + projects), experience summary, and counts of resumes, projects, and assistants.
- **Quick actions**: links to upload a resume, add a project, or start a chat.
- **Assistants**: list of your AI assistants with a “Start” button to launch a voice practice session with a chosen assistant.

### Resume
- **Upload** a resume as PDF, DOCX, or TXT via drag-and-drop or file picker.
- **AI analysis**: the backend uses OpenAI to parse the document and extract skills, experience, education, certifications, and a short professional summary.
- **Stored per user**: each user sees only their own resumes; you can upload multiple and view the extracted data and summary for each.

### Projects
- **Add projects** with title, description, technologies, role, duration, and outcomes.
- **AI analysis**: the app can analyze project complexity, skills demonstrated, and suggested talking points (depending on backend implementation).
- **CRUD**: create, list, update, and delete projects; all data is scoped to your account.

### Assistants
- **Create assistants**: define AI “interviewer” personas (e.g. technical, behavioral) with a name and system prompt.
- **List and manage**: view all your assistants and choose one to start a practice session.
- **Used in practice**: when you start a session, the assistant’s prompt shapes how the AI asks questions and gives feedback.

### Documents
- **Document management**: view and manage documents linked to your account (e.g. resumes or other uploaded files, depending on implementation).
- **Context for AI**: documents can be used to give the AI more context about you for personalized coaching.

### Chat (text + voice)
- **Sessions**: create named chat sessions; each session keeps a history of messages.
- **Send messages** by typing; the backend uses your resume and project data (and optionally documents) to tailor the AI’s answers to your background.
- **Voice input**: use the microphone to speak; speech is transcribed (browser or backend STT) and sent as text so you can practice aloud.
- **Voice output**: optionally hear the AI’s reply via text-to-speech for a more natural, hands-free practice flow.
- **Streaming**: responses can stream from the server so you see the reply as it’s generated.

### Interview session (voice practice with an assistant)
- **Start from Dashboard or Assistants**: pick an assistant and enter a dedicated practice session (route like `/interview/:assistantId`).
- **Real-time voice**: speak as the “candidate”; your speech is transcribed and sent to the backend.
- **AI as interviewer**: the backend uses the assistant’s prompt plus your resume/projects to generate relevant questions or feedback.
- **Structured responses**: the AI can return plain text and/or structured data (e.g. suggested answer, explanation, follow-up questions) for a guided practice experience.
- **WebSockets** (if used): allow low-latency, bidirectional communication for a smooth voice practice flow.

### Summary of what the app does end-to-end
1. You **sign up / log in** and optionally **upload a resume** and **add projects**.
2. The app **stores and analyzes** this data and uses it to **personalize** all AI interactions.
3. You **create assistants** to define different practice styles (e.g. technical vs behavioral).
4. You **chat** via text or voice and get answers tailored to your profile.
5. You **start an interview session** with an assistant to do **voice-based practice** with questions and feedback driven by your resume and projects.

---

## Tech Stack

### Backend
- **FastAPI**: Modern Python web framework
- **SQLAlchemy**: Database ORM
- **PostgreSQL/SQLite**: Database
- **OpenAI GPT**: AI-powered responses and analysis
- **JWT**: Authentication
- **Pydantic**: Data validation

### Frontend
- **React**: User interface library
- **Tailwind CSS**: Styling framework
- **React Router**: Navigation
- **Axios**: HTTP client
- **Web Speech API**: Voice capabilities
- **React Dropzone**: File uploads

## Installation

### Prerequisites
- Python 3.8+
- Node.js 16+
- OpenAI API key

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create environment file:
```bash
cp env.example .env
```

5. Update `.env` with your configuration:
```env
OPENAI_API_KEY=your_openai_api_key_here
SECRET_KEY=your_secret_key_here
DATABASE_URL=sqlite:///./interview_prep.db
```

6. Run the backend:
```bash
python main.py
```

The backend will be available at `http://localhost:8000`

#### Interview voice (speech-to-text) — second process on port 8001

The **Start interview** flow uses live transcription over WebSocket at `ws://localhost:8001/stt`. That is **not** started by `main.py`. For listening/transcription to work, run this in a **second** terminal (with the same venv and `OPENAI_API_KEY` in `.env` if you use an OpenAI-based STT script):

```bash
cd backend
python websocket_server_pcm.py
```

This serves the STT WebSocket on port **8001**. Optional: download the [Vosk English model](https://alphacephei.com/vosk/models) into `backend/vosk-model-en-us-0.22/` for local recognition; without it, the PCM server may fall back to simulated transcripts.

So in practice you need **three** terminals: **API** (`python main.py`), **STT** (`python websocket_server_pcm.py`), and **frontend** (`npm start`).

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm start
```

The frontend will be available at `http://localhost:3000`

## Quick start (usage)

After installation (see below), use the app as follows. For a full description of each feature, see [Application functionality](#application-functionality) above.

1. **Register / log in** — create an account or sign in to access the app.
2. **Dashboard** — see your stats and quick links to Resume, Projects, Assistants, and Chat.
3. **Resume** — upload a resume (PDF, DOCX, or TXT) to get AI-extracted skills, experience, and summary.
4. **Projects** — add projects with technologies and outcomes; the AI uses them to personalize coaching.
5. **Assistants** — create AI personas (e.g. technical or behavioral) and start a voice practice session.
6. **Chat** — start a session and ask questions by text or voice; responses are tailored to your resume and projects.
7. **Interview session** — from the Dashboard or Assistants, start a voice practice session with a chosen assistant.

## API Endpoints

### Authentication
- `POST /api/auth/register` - User registration
- `POST /api/auth/login` - User login
- `GET /api/auth/me` - Get current user

### Resume
- `POST /api/resume/upload` - Upload resume
- `GET /api/resume/` - Get user resumes
- `GET /api/resume/{id}` - Get specific resume

### Projects
- `POST /api/projects/` - Create project
- `GET /api/projects/` - Get user projects
- `PUT /api/projects/{id}` - Update project
- `DELETE /api/projects/{id}` - Delete project

### Chat
- `POST /api/chat/sessions` - Create chat session
- `GET /api/chat/sessions` - Get chat sessions
- `POST /api/chat/message` - Send message
- `GET /api/chat/sessions/{id}/messages` - Get session messages

## Configuration

### Environment Variables

#### Backend (.env)
```env
# Database
DATABASE_URL=postgresql://username:password@localhost:5432/interview_prep_db

# OpenAI
OPENAI_API_KEY=your_openai_api_key_here

# JWT
SECRET_KEY=your_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Application
DEBUG=True
HOST=0.0.0.0
PORT=8000

# CORS
FRONTEND_URL=http://localhost:3000
```

#### Frontend
Create `.env` file in frontend directory:
```env
REACT_APP_API_URL=http://localhost:8000/api
```

## Development

### Backend Development
```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development
```bash
cd frontend
npm start
```

### Database Migrations
```bash
cd backend
alembic upgrade head
```

## Deployment

### Backend Deployment
1. Set up a PostgreSQL database
2. Update `DATABASE_URL` in environment variables
3. Deploy using Docker, Heroku, or your preferred platform

### Frontend Deployment
1. Build the React app: `npm run build`
2. Deploy the `build` folder to your hosting service
3. Update API URL in environment variables

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License.

## Support

For support, please open an issue in the GitHub repository or contact the development team.

## Roadmap

- [ ] Advanced resume templates
- [ ] Interview question categories
- [ ] Performance analytics
- [ ] Multi-language support
- [ ] Mobile app
- [ ] Integration with job boards
- [ ] Video interview practice
- [ ] Collaborative features



