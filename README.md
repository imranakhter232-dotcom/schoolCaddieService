# School Caddie Service

A Django REST API backend for School Caddie, a service connecting schools, students, and teachers. This project provides comprehensive API endpoints for managing school operations, user authentication, and educational features.

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Project](#running-the-project)
- [API Documentation](#api-documentation)
- [Project Structure](#project-structure)
- [Database](#database)
- [Deployment](#deployment)
- [Contributing](#contributing)

## Features

- **User Management**: School admin, teacher, and student authentication
- **School Management**: Multi-school support with custom school IDs
- **Student Management**: Track student information and progress
- **Teacher Management**: Manage teacher profiles and assignments
- **RESTful API**: Built with Django REST Framework
- **CORS Support**: Configured for cross-origin requests
- **Database**: PostgreSQL support with Django ORM
- **Payment Integration**: Stripe integration for transactions
- **Media Handling**: Pillow support for image processing
- **ASGI/WSGI Support**: Production-ready with Gunicorn

## Tech Stack

- **Backend**: Django 6.0.1
- **API Framework**: Django REST Framework 3.16.1
- **Database**: PostgreSQL 15+
- **Server**: Gunicorn 23.0.0
- **Authentication**: Django's built-in auth with custom user models
- **Payment**: Stripe 14.1.0
- **Image Processing**: Pillow 12.1.0
- **CORS**: django-cors-headers 4.9.0
- **Environment**: python-dotenv 1.2.1

## Prerequisites

- Python 3.10+
- PostgreSQL 12+
- pip (Python package manager)
- Virtual environment (recommended)

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/imranakhter232-dotcom/schoolCaddieService.git
   cd schoolCaddieService
   ```

2. **Create a virtual environment**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Create environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your configuration:
   ```
   SECRET_KEY=your-secret-key
   DEBUG=True
   DATABASE_URL=postgresql://user:password@localhost:5432/schoolcaddie
   STRIPE_KEY=your-stripe-key
   ```

5. **Setup PostgreSQL database**
   ```bash
   createdb schoolcaddie
   ```

## Configuration

### Environment Variables

Create a `.env` file in the root directory:

```env
# Django Settings
DEBUG=False
SECRET_KEY=your-production-secret-key
ALLOWED_HOSTS=api.schoolcaddie.com,localhost,127.0.0.1

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/schoolcaddie

# Stripe
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLIC_KEY=pk_test_...

# CORS
CORS_ALLOWED_ORIGINS=https://frontend.com,http://localhost:3000
```

### SSL Certificates

SSL certificates (`cert.crt`, `cert.key`) are provided in the root directory for development purposes.

## Running the Project

### Development Server

1. **Apply migrations**
   ```bash
   python manage.py migrate
   ```

2. **Create a superuser**
   ```bash
   python manage.py createsuperuser
   ```

3. **Run development server**
   ```bash
   python manage.py runserver
   ```
   The API will be available at `http://localhost:8000`

### Production with Gunicorn

```bash
gunicorn usproject.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

Or use ASGI for async support:

```bash
python -m uvicorn usproject.asgi:application --host 0.0.0.0 --port 8000 --workers 4
```

## API Documentation

### Base URL

- Development: `http://localhost:8000/api/`
- Production: `https://api.schoolcaddie.com/`

### Available Endpoints

The project includes the following main applications:

- **usapp**: Core application with general endpoints
- **students**: Student-related endpoints
- **teachers**: Teacher-related endpoints
- **school**: School management endpoints

For detailed endpoint documentation, refer to the Django admin panel at `/admin/` or check the `urls.py` files in each app.

## Project Structure

```
schoolCaddieService/
├── usproject/              # Main Django project
│   ├── settings.py         # Project settings
│   ├── urls.py             # URL routing
│   ├── wsgi.py             # WSGI configuration
│   └── asgi.py             # ASGI configuration
├── usapp/                  # Main application
│   ├── models.py           # Database models
│   ├── views.py            # API views
│   ├── serializers.py      # DRF serializers
│   └── urls.py             # App URL routing
├── students/               # Student management app
├── teachers/               # Teacher management app
├── school/                 # School management app
├── manage.py               # Django CLI
├── requirements.txt        # Python dependencies
├── cert.crt & cert.key     # SSL certificates
└── README.md               # This file
```

## Database

### Models

The application uses Django ORM with custom user models for:

- **SchoolUser**: Custom user model with school association
- **Student**: Student information and enrollment
- **Teacher**: Teacher profiles and assignments
- **School**: School details and configuration

### Migrations

Apply database migrations:

```bash
# Show pending migrations
python manage.py showmigrations

# Apply all migrations
python manage.py migrate

# Create new migration
python manage.py makemigrations
```

## Deployment

### Using Gunicorn + Nginx

1. **Install Gunicorn**
   ```bash
   pip install gunicorn
   ```

2. **Run Gunicorn**
   ```bash
   gunicorn usproject.wsgi:application --bind 127.0.0.1:8000 --workers 4 --timeout 60
   ```

3. **Configure Nginx** as a reverse proxy pointing to Gunicorn

### Using Docker

Create a `Dockerfile`:

```dockerfile
FROM python:3.10
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["gunicorn", "usproject.wsgi:application", "--bind", "0.0.0.0:8000"]
```

### Environment Variables for Production

- Set `DEBUG=False`
- Use a strong `SECRET_KEY`
- Configure allowed hosts properly
- Use environment-specific database URLs
- Enable HTTPS and CORS appropriately

## Contributing

1. Create a feature branch (`git checkout -b feature/feature-name`)
2. Make your changes
3. Add tests if applicable
4. Commit changes (`git commit -am 'Add feature'`)
5. Push to the branch (`git push origin feature/feature-name`)
6. Create a Pull Request

## License

[Add your license information here]

## Support

For issues or questions, please create an issue in the repository or contact the development team.
