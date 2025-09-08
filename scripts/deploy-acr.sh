#!/bin/bACR_NAME="ilinkexamportalacr"
IMAGE_NAME="ilink-exam-portal"
TAG="latestportal"

# ILink Exam Portal ACR Deployment Script
# This script builds and pushes the Docker image to Azure Container Registry

set -e  # Exit on any error

# Default values
ACR_NAME="ilinkexamportalacr"
IMAGE_NAME="ilink-exam-portal"
TAG="latest"
VERSION=""
SKIP_BUILD=false
SKIP_PUSH=false
FORCE=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
WHITE='\033[1;37m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_header() {
    echo -e "${CYAN}$1${NC}"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --acr-name NAME      ACR name (default: linkexamportalacr)"
    echo "  --image-name NAME    Image name (default: ilink-exam-portal)"
    echo "  --tag TAG           Image tag (default: latest)"
    echo "  --version VERSION   Additional version tag to create"
    echo "  --skip-build        Skip building the image"
    echo "  --skip-push         Skip pushing the image"
    echo "  --force             Skip confirmation prompts"
    echo "  --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                          # Basic deployment"
    echo "  $0 --version v1.2.3                       # Tag with version"
    echo "  $0 --skip-build --tag existing-tag        # Push existing image"
    echo "  $0 --force --version v1.2.3               # Skip confirmation"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --acr-name)
            ACR_NAME="$2"
            shift 2
            ;;
        --image-name)
            IMAGE_NAME="$2"
            shift 2
            ;;
        --tag)
            TAG="$2"
            shift 2
            ;;
        --version)
            VERSION="$2"
            shift 2
            ;;
        --skip-build)
            SKIP_BUILD=true
            shift
            ;;
        --skip-push)
            SKIP_PUSH=true
            shift
            ;;
        --force)
            FORCE=true
            shift
            ;;
        --help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Function to check if Azure CLI is installed
check_azure_cli() {
    if ! command -v az &> /dev/null; then
        print_error "Azure CLI is not installed. Please install it first."
        echo "Download from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
        exit 1
    fi
    print_status "Azure CLI is available"
}

# Function to check if Docker is running
check_docker() {
    if ! docker version &> /dev/null; then
        print_error "Docker is not running. Please start Docker."
        exit 1
    fi
    print_status "Docker is running"
}

# Function to check Azure login status
check_azure_login() {
    if ! az account show &> /dev/null; then
        print_warning "Not logged in to Azure. Please login..."
        if ! az login; then
            print_error "Failed to login to Azure"
            exit 1
        fi
    fi
    
    USER=$(az account show --query user.name -o tsv 2>/dev/null)
    print_status "Logged in to Azure as: $USER"
}

# Function to login to ACR
connect_acr() {
    print_info "Logging in to ACR: $ACR_NAME..."
    if ! az acr login --name "$ACR_NAME"; then
        print_error "Failed to login to ACR: $ACR_NAME"
        echo "Make sure the ACR exists and you have access permissions"
        exit 1
    fi
    print_status "Successfully logged in to ACR"
}

# Function to build Docker image
build_docker_image() {
    local full_image_name="$1"
    
    print_info "Building Docker image: $full_image_name..."
    
    # Change to project root directory
    project_root=$(dirname "$(dirname "$0")")
    cd "$project_root"
    
    if ! docker build -t "$full_image_name" . --no-cache; then
        print_error "Failed to build Docker image"
        exit 1
    fi
    
    print_status "Successfully built Docker image"
}

# Function to push Docker image
push_docker_image() {
    local full_image_name="$1"
    
    print_info "Pushing Docker image: $full_image_name..."
    
    if ! docker push "$full_image_name"; then
        print_error "Failed to push Docker image"
        exit 1
    fi
    
    print_status "Successfully pushed Docker image"
}

# Function to tag image with version
add_version_tag() {
    local full_image_name="$1"
    local version_tag="$2"
    
    print_info "Tagging image with version: $version_tag..."
    
    local version_image_name="${full_image_name%:*}:$version_tag"
    
    if ! docker tag "$full_image_name" "$version_image_name"; then
        print_error "Failed to tag Docker image"
        exit 1
    fi
    
    print_status "Successfully tagged image: $version_image_name"
    echo "$version_image_name"
}

# Main execution
main() {
    print_header "🚀 ILink Exam Portal ACR Deployment"
    echo -e "${YELLOW}ACR: $ACR_NAME${NC}"
    echo -e "${YELLOW}Image: $IMAGE_NAME${NC}"
    echo -e "${YELLOW}Tag: $TAG${NC}"
    
    print_header "🔍 Pre-flight checks..."
    
    # Check prerequisites
    check_azure_cli
    check_docker
    check_azure_login
    connect_acr
    
    # Construct full image name
    FULL_IMAGE_NAME="$ACR_NAME.azurecr.io/$IMAGE_NAME:$TAG"
    
    print_header "📋 Deployment Summary:"
    echo -e "${WHITE}  Registry: $ACR_NAME.azurecr.io${NC}"
    echo -e "${WHITE}  Image: $IMAGE_NAME${NC}"
    echo -e "${WHITE}  Tag: $TAG${NC}"
    echo -e "${WHITE}  Full Name: $FULL_IMAGE_NAME${NC}"
    
    if [[ -n "$VERSION" ]]; then
        echo -e "${WHITE}  Version Tag: $VERSION${NC}"
    fi
    
    # Confirm before proceeding (unless Force is used)
    if [[ "$FORCE" != true ]]; then
        echo ""
        print_warning "This will build and push the image to ACR. Continue? (y/N): "
        read -r confirmation
        if [[ ! "$confirmation" =~ ^[Yy]$ ]]; then
            print_error "Deployment cancelled by user"
            exit 0
        fi
    fi
    
    print_header "🚀 Starting deployment..."
    
    # Build image
    if [[ "$SKIP_BUILD" != true ]]; then
        build_docker_image "$FULL_IMAGE_NAME"
    else
        print_warning "Skipping build (--skip-build specified)"
    fi
    
    # Add version tag if specified
    VERSION_IMAGE_NAME=""
    if [[ -n "$VERSION" ]]; then
        VERSION_IMAGE_NAME=$(add_version_tag "$FULL_IMAGE_NAME" "$VERSION")
    fi
    
    # Push images
    if [[ "$SKIP_PUSH" != true ]]; then
        push_docker_image "$FULL_IMAGE_NAME"
        
        if [[ -n "$VERSION_IMAGE_NAME" ]]; then
            push_docker_image "$VERSION_IMAGE_NAME"
        fi
    else
        print_warning "Skipping push (--skip-push specified)"
    fi
    
    print_header "🎉 Deployment completed successfully!"
    print_header "📍 Image locations:"
    echo -e "${WHITE}  Latest: $FULL_IMAGE_NAME${NC}"
    
    if [[ -n "$VERSION_IMAGE_NAME" ]]; then
        echo -e "${WHITE}  Version: $VERSION_IMAGE_NAME${NC}"
    fi
    
    print_header "💡 Next steps:"
    echo -e "${WHITE}  • Update your Azure Container Apps or AKS deployment to use the new image${NC}"
    echo -e "${WHITE}  • Verify the deployment in Azure Portal${NC}"
    echo -e "${WHITE}  • Check application logs after deployment${NC}"
}

# Run main function
main "$@"
