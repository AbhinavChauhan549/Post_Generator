pipeline {
    agent any

    environment {
        COMPOSE_PROJECT_NAME = 'linkedin-generator'
    }

    stages {

        stage('Checkout') {
            steps {
                git branch: 'main',
                    url: 'https://github.com/AbhinavChauhan549/Post_Generator.git'
            }
        }

        stage('Create Environment File') {
            steps {
                withCredentials([
                    string(credentialsId: 'google-api-key', variable: 'GOOGLE_API_KEY'),
                    string(credentialsId: 'groq-api-key', variable: 'GROQ_API_KEY'),
                    string(credentialsId: 'tavily-api-key', variable: 'TAVILY_API_KEY')
                ]) {
                    powershell '''
                        @"
GOOGLE_API_KEY=$env:GOOGLE_API_KEY
GROQ_API_KEY=$env:GROQ_API_KEY
TAVILY_API_KEY=$env:TAVILY_API_KEY
"@ | Set-Content -Path .env -Encoding ascii
                    '''
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                bat 'docker compose build'
            }
        }

        stage('Stop Old Containers') {
    steps {
        bat 'docker compose down --remove-orphans'
        bat 'docker rm -f linkedin-backend linkedin-frontend 2>NUL || exit /b 0'
    }
}

        stage('Deploy Containers') {
            steps {
                bat 'docker compose up -d'
            }
        }

        stage('Verify Deployment') {
            steps {
                bat 'docker compose ps'
            }
        }
    }

    post {
        always {
            powershell 'if (Test-Path .env) { Remove-Item .env -Force }'
        }

        success {
            echo 'LinkedIn Post Generator deployed successfully!'
        }

        failure {
            echo 'Deployment failed. Check Jenkins console output.'
        }
    }
}