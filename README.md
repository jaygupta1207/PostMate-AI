# 🤖 PostMate AI

**Your AI-powered LinkedIn Posting Assistant**

PostMate AI is a Telegram-based AI assistant that helps users create professional LinkedIn posts from simple ideas, text, or images.

It uses Google Gemini to transform raw thoughts into polished English LinkedIn content and integrates with Buffer to manage drafts, publishing, and scheduling.

## ✨ Features

- 💬 **Telegram Integration** – Interact with the assistant directly through Telegram.
- 🧠 **AI-Powered Writing** – Convert simple ideas into professional LinkedIn posts using Google Gemini.
- 🌐 **Language Transformation** – Turn Hinglish or informal thoughts into polished English content.
- 🖼️ **Image Support** – Generate LinkedIn-ready captions using images and user-provided context.
- 👀 **Post Review & Approval** – Review AI-generated content before publishing.
- 📝 **Save as Draft** – Save posts to Buffer for later editing.
- 🚀 **Publish Now** – Publish approved posts through Buffer.
- 📅 **Custom Scheduling** – Schedule posts for a specific date and time.
- 🔁 **Weekly Routine** – Set recurring weekly time slots for scheduling approved posts.

## 🛠️ Tech Stack

- Python
- Telegram Bot API
- Google Gemini API
- Buffer API
- Python Telegram Bot
- Render (Deployment)

## ⚙️ How It Works

1. Send an idea, text, or image to the Telegram bot.
2. Gemini analyzes the input and creates a professional LinkedIn post.
3. Review the generated content.
4. Approve the post.
5. Choose to save it as a draft, publish it now, or schedule it through Buffer.

## 🏗️ Project Structure

```text
PostMate-AI/
│
├── ai_writer.py       # AI content generation
├── bot.py             # Telegram bot and user interaction
├── linkedin.py        # Buffer and LinkedIn integration
├── routine.py         # Weekly scheduling routines
├── requirements.txt   # Python dependencies
└── .gitignore         # Ignored files and secrets
```

## 🔐 Environment Variables

Create a `.env` file and configure the required API credentials:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
GEMINI_API_KEY=your_gemini_api_key
BUFFER_API_KEY=your_buffer_api_key
```

**Never upload your actual `.env` file or API credentials to GitHub.**

## 🚀 Deployment

The application is deployed using Render and uses a Telegram webhook to receive bot updates.

## 🎯 Project Goal

The goal of PostMate AI is to simplify LinkedIn content creation by reducing the effort required to write, refine, and manage professional posts.

## 👨‍💻 Developer

**Jay Gupta**

  AI Automation Enthusiast

---

*Built with Python, Gemini AI, Telegram, and Buffer.*
