#!/usr/bin/env python3
"""
Ubuntu Image Fetcher - Enhanced Version
A mindful tool for downloading images from the web with Ubuntu principles:
- Community: Connect to the wider web
- Respect: Handle errors gracefully
- Sharing: Organize images for sharing
- Practicality: Serve real needs

Features:
- Multiple URL support
- Duplicate detection
- Security precautions
- HTTP header validation
- Comprehensive error handling
"""

import requests
import os
import hashlib
import mimetypes
from urllib.parse import urlparse, unquote
from pathlib import Path
import time
import json
from typing import List, Dict, Set

class UbuntuImageFetcher:
    def __init__(self):
        self.base_dir = "Fetched_Images"
        self.metadata_file = os.path.join(self.base_dir, "metadata.json")
        self.downloaded_hashes: Set[str] = set()
        self.session = requests.Session()
        
        # Set up session with reasonable headers
        self.session.headers.update({
            'User-Agent': 'Ubuntu-Image-Fetcher/1.0 (Educational Tool)',
            'Accept': 'image/*,*/*;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive'
        })
        
        # Load existing metadata
        self._load_metadata()
    
    def _load_metadata(self):
        """Load existing download metadata to prevent duplicates"""
        try:
            if os.path.exists(self.metadata_file):
                with open(self.metadata_file, 'r') as f:
                    metadata = json.load(f)
                    self.downloaded_hashes = set(metadata.get('hashes', []))
        except Exception as e:
            print(f"⚠ Warning: Could not load metadata - {e}")
    
    def _save_metadata(self):
        """Save download metadata"""
        try:
            os.makedirs(self.base_dir, exist_ok=True)
            metadata = {
                'hashes': list(self.downloaded_hashes),
                'last_updated': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            with open(self.metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2)
        except Exception as e:
            print(f"⚠ Warning: Could not save metadata - {e}")
    
    def _get_content_hash(self, content: bytes) -> str:
        """Generate SHA-256 hash of content for duplicate detection"""
        return hashlib.sha256(content).hexdigest()
    
    def _is_safe_content_type(self, content_type: str) -> bool:
        """Check if content type is a safe image format"""
        safe_types = [
            'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 
            'image/webp', 'image/bmp', 'image/tiff', 'image/svg+xml'
        ]
        return any(content_type.lower().startswith(safe_type) for safe_type in safe_types)
    
    def _validate_response(self, response: requests.Response, url: str) -> Dict[str, any]:
        """Validate HTTP response and extract important information"""
        validation_result = {
            'valid': False,
            'content_type': None,
            'content_length': None,
            'filename': None,
            'extension': None,
            'warnings': []
        }
        
        # Check content type
        content_type = response.headers.get('content-type', '').lower()
        validation_result['content_type'] = content_type
        
        if not self._is_safe_content_type(content_type):
            validation_result['warnings'].append(f"Potentially unsafe content type: {content_type}")
            return validation_result
        
        # Check content length
        content_length = response.headers.get('content-length')
        if content_length:
            content_length = int(content_length)
            validation_result['content_length'] = content_length
            
            # Warn about very large files (> 50MB)
            if content_length > 50 * 1024 * 1024:
                validation_result['warnings'].append(f"Large file size: {content_length / (1024*1024):.1f}MB")
        
        # Extract filename and extension
        filename = self._extract_filename(url, content_type)
        validation_result['filename'] = filename
        validation_result['extension'] = Path(filename).suffix
        
        validation_result['valid'] = True
        return validation_result
    
    def _extract_filename(self, url: str, content_type: str = None) -> str:
        """Extract or generate appropriate filename"""
        parsed_url = urlparse(url)
        filename = os.path.basename(unquote(parsed_url.path))
        
        # If no filename in URL, generate one
        if not filename or '.' not in filename:
            # Try to get extension from content type
            extension = mimetypes.guess_extension(content_type) if content_type else '.jpg'
            if not extension:
                extension = '.jpg'
            
            # Generate filename with timestamp
            timestamp = int(time.time())
            filename = f"image_{timestamp}{extension}"
        
        # Ensure filename is safe
        filename = "".join(c for c in filename if c.isalnum() or c in "._-")
        
        return filename
    
    def _handle_filename_conflict(self, filepath: str) -> str:
        """Handle filename conflicts by adding counter"""
        if not os.path.exists(filepath):
            return filepath
        
        base_path = Path(filepath)
        stem = base_path.stem
        suffix = base_path.suffix
        counter = 1
        
        while True:
            new_filename = f"{stem}_{counter}{suffix}"
            new_filepath = base_path.parent / new_filename
            if not os.path.exists(new_filepath):
                return str(new_filepath)
            counter += 1
    
    def download_image(self, url: str) -> Dict[str, any]:
        """Download a single image with comprehensive error handling"""
        result = {
            'success': False,
            'url': url,
            'filename': None,
            'filepath': None,
            'message': '',
            'warnings': [],
            'duplicate': False
        }
        
        try:
            print(f"🌐 Connecting to: {url}")
            
            # Make request with timeout
            response = self.session.get(url, timeout=30, stream=True)
            response.raise_for_status()
            
            # Validate response
            validation = self._validate_response(response, url)
            if not validation['valid']:
                result['message'] = f"Invalid content type: {validation['content_type']}"
                result['warnings'] = validation['warnings']
                return result
            
            result['warnings'].extend(validation['warnings'])
            
            # Download content
            content = response.content
            
            # Check for duplicates
            content_hash = self._get_content_hash(content)
            if content_hash in self.downloaded_hashes:
                result['duplicate'] = True
                result['message'] = "Image already downloaded (duplicate detected)"
                return result
            
            # Create directory
            os.makedirs(self.base_dir, exist_ok=True)
            
            # Prepare filepath
            filename = validation['filename']
            filepath = os.path.join(self.base_dir, filename)
            filepath = self._handle_filename_conflict(filepath)
            
            # Save image
            with open(filepath, 'wb') as f:
                f.write(content)
            
            # Update tracking
            self.downloaded_hashes.add(content_hash)
            
            result.update({
                'success': True,
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'message': f"Successfully downloaded ({len(content)} bytes)",
                'content_type': validation['content_type']
            })
            
            return result
            
        except requests.exceptions.Timeout:
            result['message'] = "Connection timeout - server too slow"
        except requests.exceptions.ConnectionError:
            result['message'] = "Connection failed - check URL and internet"
        except requests.exceptions.HTTPError as e:
            result['message'] = f"HTTP error {e.response.status_code}: {e.response.reason}"
        except requests.exceptions.RequestException as e:
            result['message'] = f"Request error: {str(e)}"
        except IOError as e:
            result['message'] = f"File system error: {str(e)}"
        except Exception as e:
            result['message'] = f"Unexpected error: {str(e)}"
        
        return result
    
    def download_multiple_images(self, urls: List[str]) -> List[Dict[str, any]]:
        """Download multiple images with progress tracking"""
        results = []
        total = len(urls)
        
        print(f"\n🚀 Starting batch download of {total} images...")
        print("=" * 50)
        
        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{total}] Processing...")
            result = self.download_image(url)
            results.append(result)
            
            # Display result
            if result['success']:
                print(f"✅ {result['filename']}")
                print(f"   📁 {result['filepath']}")
                if result['warnings']:
                    for warning in result['warnings']:
                        print(f"   ⚠️  {warning}")
            elif result['duplicate']:
                print(f"🔄 Duplicate skipped")
            else:
                print(f"❌ Failed: {result['message']}")
            
            # Small delay to be respectful
            if i < total:
                time.sleep(0.5)
        
        return results
    
    def print_summary(self, results: List[Dict[str, any]]):
        """Print download summary statistics"""
        successful = sum(1 for r in results if r['success'])
        duplicates = sum(1 for r in results if r['duplicate'])
        failed = len(results) - successful - duplicates
        
        print("\n" + "=" * 50)
        print("📊 DOWNLOAD SUMMARY")
        print("=" * 50)
        print(f"✅ Successful downloads: {successful}")
        print(f"🔄 Duplicates skipped: {duplicates}")
        print(f"❌ Failed downloads: {failed}")
        print(f"📈 Total processed: {len(results)}")
        
        if successful > 0:
            print(f"📁 Images saved to: {os.path.abspath(self.base_dir)}")
        
        print("\n🌍 Connection strengthened. Community enriched.")
        print("🤝 Thank you for practicing mindful downloading!")
    
    def cleanup(self):
        """Save metadata and cleanup resources"""
        self._save_metadata()
        self.session.close()

def get_urls_from_user() -> List[str]:
    """Get URLs from user input"""
    urls = []
    print("Welcome to the Ubuntu Image Fetcher - Enhanced Edition")
    print("A tool for mindfully collecting images from the web")
    print("\n🔒 Security features enabled:")
    print("   • Content type validation")
    print("   • Duplicate detection")
    print("   • File size warnings")
    print("   • Safe filename handling")
    
    print("\nEnter image URLs (one per line, empty line to finish):")
    
    while True:
        url = input("URL: ").strip()
        if not url:
            break
        
        # Basic URL validation
        if not url.startswith(('http://', 'https://')):
            print("⚠️  Please enter a valid URL starting with http:// or https://")
            continue
        
        urls.append(url)
        print(f"✓ Added ({len(urls)} total)")
    
    return urls

def main():
    """Main function"""
    fetcher = UbuntuImageFetcher()
    
    try:
        urls = get_urls_from_user()
        
        if not urls:
            print("No URLs provided. Goodbye! 👋")
            return
        
        # Download images
        results = fetcher.download_multiple_images(urls)
        
        # Print summary
        fetcher.print_summary(results)
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Download interrupted by user")
        print("🤝 Thank you for using Ubuntu Image Fetcher")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {e}")
    finally:
        fetcher.cleanup()

if __name__ == "__main__":
    main()