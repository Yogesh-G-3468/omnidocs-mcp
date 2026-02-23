"""
Auto-discovery logic for parsing package manager manifests and dynamically finding documentation URLs.
"""
import json
import re
import urllib.request
import urllib.error
from pathlib import Path

def parse_requirements_txt(file_path: Path) -> list[str]:
    """Parse a requirements.txt file and extract pure package names."""
    packages = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Remove comments
                if line.startswith('#') or not line:
                    continue
                # Strip versions starting with ==, >=, <=, ~, !
                # Split at the first space, comment, or version specifier
                match = re.match(r'^([a-zA-Z0-9_\-]+)', line)
                if match:
                    packages.append(match.group(1))
    except Exception as e:
        print(f"Error reading requirements.txt: {e}")
    return packages

def parse_package_json(file_path: Path) -> list[str]:
    """Parse a package.json file and extract all dependencies and devDependencies."""
    packages = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if 'dependencies' in data:
                packages.extend(data['dependencies'].keys())
            if 'devDependencies' in data:
                packages.extend(data['devDependencies'].keys())
    except Exception as e:
        print(f"Error reading package.json: {e}")
    return packages

def discover_pypi_urls(package_name: str) -> dict:
    """Hit the PyPI JSON API to find docs and changelog URLs for a python package."""
    api_url = f"https://pypi.org/pypi/{package_name}/json"
    result = {"docs_url": None, "changelog_url": None}
    try:
        req = urllib.request.Request(api_url, headers={'User-Agent': 'docs-context-server/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            info = data.get('info', {})
            
            urls = info.get('project_urls') or {}
            # Fallbacks: Try to find a doc URL
            result['docs_url'] = (
                urls.get('Documentation') or 
                urls.get('Homepage') or 
                info.get('docs_url') or 
                info.get('home_page')
            )
            
            # Try to find a changelog
            result['changelog_url'] = (
                urls.get('Changelog') or 
                urls.get('Release Notes') or 
                urls.get('Source')
            )
    except urllib.error.URLError:
        pass # Silently skip errors (e.g., package not found)
    except Exception as e:
        print(f"Error processing PyPI package {package_name}: {e}")
        pass
    
    return result

def discover_npm_urls(package_name: str) -> dict:
    """Hit the NPM Registry API to find docs and URLs for an npm package."""
    api_url = f"https://registry.npmjs.org/{package_name}"
    result = {"docs_url": None, "changelog_url": None}
    try:
        req = urllib.request.Request(api_url, headers={'User-Agent': 'docs-context-server/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            
            result['docs_url'] = data.get('homepage')
            
            # If no homepage, check the repository
            if not result['docs_url'] and 'repository' in data:
                repo = data['repository']
                if isinstance(repo, dict) and 'url' in repo:
                    # Clean up git+https://...
                    url = repo['url'].replace('git+', '').replace('git://', 'https://')
                    if url.endswith('.git'):
                        url = url[:-4]
                    result['docs_url'] = url
            
            # For NPM, changelog is often just the GitHub releases page if it's hosted there
            if result['docs_url'] and 'github.com' in result['docs_url']:
                result['changelog_url'] = result['docs_url'].rstrip('/') + '/releases'
                
    except urllib.error.URLError:
        pass
    except Exception as e:
        print(f"Error processing NPM package {package_name}: {e}")
        pass
        
    return result

def discover_manifest(manifest_path_str: str) -> dict:
    """
    Given a path to package.json or requirements.txt, extract all packages
    and return a dictionary ready to be merged into libraries.yaml.
    """
    manifest_path = Path(manifest_path_str)
    new_libraries = {}
    
    if not manifest_path.exists() or not manifest_path.is_file():
        return new_libraries
        
    if manifest_path.name.endswith("requirements.txt"):
        packages = parse_requirements_txt(manifest_path)
        for pkg in packages:
            urls = discover_pypi_urls(pkg)
            if urls['docs_url']:
                new_libraries[pkg] = {
                    "docs_url": urls['docs_url'],
                    "changelog_url": urls.get('changelog_url', ""),
                    "ttl_hours": 24
                }
                
    elif manifest_path.name.endswith("package.json"):
        packages = parse_package_json(manifest_path)
        for pkg in packages:
            urls = discover_npm_urls(pkg)
            if urls['docs_url']:
                # Clean up NPM scope names for yaml keys (e.g. @types/react -> types-react)
                safe_pkg_name = pkg.replace('@', '').replace('/', '-')
                new_libraries[safe_pkg_name] = {
                    "docs_url": urls['docs_url'],
                    "changelog_url": urls.get('changelog_url', ""),
                    "ttl_hours": 24
                }

    return new_libraries
