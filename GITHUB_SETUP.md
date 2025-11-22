# GitHub Setup Instructions

This guide explains how to push the Enviropi project to GitHub.

## Step 1: Create Repository on GitHub

1. Go to https://github.com/new
2. Enter repository name: `enviropi` (or your preferred name)
3. Description: "Raspberry Pi-based basement environmental monitoring system with Prometheus and Grafana"
4. Choose visibility: Public or Private
5. **DO NOT** initialize with README, .gitignore, or license (we already have these)
6. Click "Create repository"

## Step 2: Connect Local Repository to GitHub

Replace `YOUR_USERNAME` with your GitHub username:

```bash
cd /Users/lawiak/data/enviropi

# Add the remote repository
git remote add origin https://github.com/YOUR_USERNAME/enviropi.git

# Verify the remote was added
git remote -v
```

Expected output:
```
origin  https://github.com/YOUR_USERNAME/enviropi.git (fetch)
origin  https://github.com/YOUR_USERNAME/enviropi.git (push)
```

## Step 3: Push to GitHub

### Using HTTPS (Password/Token Authentication)

```bash
git push -u origin main
```

When prompted for password:
- Use your GitHub username
- Use a Personal Access Token (not your password)
  - Go to GitHub Settings > Developer settings > Personal access tokens
  - Generate new token with `repo` scope
  - Paste the token as your password

### Using SSH (Recommended)

If you have SSH keys configured with GitHub:

```bash
# First, update the remote URL to use SSH
git remote set-url origin git@github.com:YOUR_USERNAME/enviropi.git

# Then push
git push -u origin main
```

## Step 4: Verify on GitHub

1. Go to https://github.com/YOUR_USERNAME/enviropi
2. You should see all files and folders
3. The README.md should be displayed on the homepage
4. Check that all scripts are present in the `scripts/` folder
5. Check that documentation is in the `docs/` folder

## Step 5: Create Deployment Instructions

Add a `DEPLOY.md` file with step-by-step instructions for deploying on new Pis:

```bash
# This is already included in docs/SETUP.md
# Consider creating a quick-start version if needed
```

## Making Updates

After making changes locally:

```bash
# Stage changes
git add .

# Commit
git commit -m "Your commit message"

# Push to GitHub
git push origin main
```

## Creating Releases

To create a version release on GitHub:

```bash
# Create a tag
git tag -a v1.0 -m "First release of Enviropi monitoring system"

# Push the tag
git push origin v1.0
```

Then on GitHub:
1. Go to Releases page
2. Click "Draft a new release"
3. Select the v1.0 tag
4. Add release notes
5. Publish release

## Updating Temperature Calibration

If you need to update the temperature offset in the repository:

```bash
# Update both files
nano enviropi/basement_monitor.py        # Change line 293
nano enviropi/enviro_prometheus_exporter.py  # Change line 60

# Commit
git add enviropi/
git commit -m "Adjust temperature offset to -2.5°C based on calibration"

# Push
git push origin main
```

## Adding Documentation

To add more documentation:

```bash
# Create file
nano docs/FILENAME.md

# Add and commit
git add docs/FILENAME.md
git commit -m "Add documentation for [topic]"

# Push
git push origin main
```

## Syncing Changes from Repository

To pull the latest changes from GitHub to your local system:

```bash
git pull origin main
```

## Updating Scripts on Raspberry Pis

After pushing to GitHub, to update scripts on your Pis:

```bash
# On Enviropi Pi or Storage Pi
cd ~
git clone https://github.com/YOUR_USERNAME/enviropi.git enviropi-repo
cd enviropi-repo

# Run setup script
./scripts/setup-enviropi.sh  # or setup-storage-pi.sh

# Or if already cloned
cd ~/enviropi-repo
git pull origin main
./scripts/setup-enviropi.sh
```

## GitHub Actions (Optional)

You can set up automated testing or deployment:

```bash
mkdir -p .github/workflows
nano .github/workflows/test.yml
```

Example workflow to validate scripts:

```yaml
name: Validate Scripts

on: [push, pull_request]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Check shell scripts
        run: |
          apt-get update && apt-get install -y shellcheck
          shellcheck scripts/*.sh
```

## Troubleshooting

### Authentication Error
```
fatal: Authentication failed for 'https://github.com/...'
```
Solution:
- Check you're using a Personal Access Token (not your password)
- Or switch to SSH authentication

### Push Rejected
```
error: failed to push some refs to ...
```
Solution:
```bash
# Pull latest changes first
git pull origin main

# Then push
git push origin main
```

### Remote URL Incorrect
```bash
# Check current URL
git remote -v

# Update if needed
git remote set-url origin https://github.com/YOUR_USERNAME/enviropi.git
```

## Additional Resources

- [GitHub Documentation](https://docs.github.com)
- [Git Commands Reference](https://git-scm.com/docs)
- [Personal Access Tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token)
- [SSH Keys Setup](https://docs.github.com/en/authentication/connecting-to-github-with-ssh)
