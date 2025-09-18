#!/usr/bin/env python3
"""
Raspberry Pi Camera Module 3 Controller

A comprehensive camera control script for Raspberry Pi Camera Module 3 connected to Pi 4B.
Supports multiple operation modes with extensive customization options.

Features:
- 📸 High-resolution photos (4608x2592) with custom naming
- 🎬 Full HD video recording (1920x1080) with H.264/MP4 output  
- ⏰ Time-lapse photography with interval and duration controls
- 📺 Live preview mode for camera positioning
- 🛠️ Robust error handling and graceful shutdown
- 📁 Organized output with timestamp-based file naming

Hardware Requirements:
- Raspberry Pi 4B
- Raspberry Pi Camera Module 3 (IMX708 sensor)
- Adequate storage for high-resolution content

Software Requirements:
- Python 3.7+
- picamera2 library
- OpenCV (optional, for enhanced live view)
- ffmpeg (optional, for MP4 conversion)

Usage Examples:
    python3 camera.py picture                    # Take a photo
    python3 camera.py picture -f my_photo.jpg    # Custom filename
    python3 camera.py video 30                   # 30-second video
    python3 camera.py timelapse --interval 5 --count 100  # 100 photos, 5s apart
    python3 camera.py live 60                    # Live view for 60 seconds
    
Author: Camera Controller for Raspberry Pi
Date: September 2025
Version: 1.0
"""

import sys
import time
import argparse
import signal
from datetime import datetime
from pathlib import Path

try:
    from picamera2 import Picamera2
    from picamera2.encoders import H264Encoder, Quality
    from picamera2.outputs import FileOutput
    import cv2
    import numpy as np
except ImportError as e:
    print(f"Error importing required libraries: {e}")
    print("Please install required packages:")
    print("sudo apt install -y python3-picamera2 python3-opencv")
    print("pip install opencv-python")
    sys.exit(1)


class PiCamera3Controller:
    """
    Controller class for Raspberry Pi Camera Module 3
    """
    
    def __init__(self, output_dir="./captures"):
        """
        Initialize the camera controller
        
        Args:
            output_dir (str): Directory to save captured files
        """
        self.picam2 = None
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.is_recording = False
        self.is_running = False
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        print(f"\nReceived signal {signum}. Shutting down...")
        self.is_running = False
        self.stop_recording()
        self.cleanup()
        sys.exit(0)
    
    def initialize(self):
        """
        Initialize the camera with optimal settings for Camera Module 3
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.picam2 = Picamera2()
            
            # Try to get camera properties (if available)
            try:
                # Some versions use camera_properties instead of camera_info
                if hasattr(self.picam2, 'camera_properties'):
                    props = self.picam2.camera_properties
                    print(f"Camera Model: {props.get('Model', 'Camera Module 3')}")
                else:
                    print("Camera Model: Raspberry Pi Camera Module 3")
            except Exception:
                print("Camera Model: Raspberry Pi Camera Module 3")
            
            # Configure for high-quality photos
            photo_config = self.picam2.create_still_configuration(
                main={"size": (4608, 2592)},  # Full resolution for Camera Module 3
                lores={"size": (640, 480)},   # Lower resolution for preview
                display="lores"
            )
            
            self.picam2.configure(photo_config)
            self.picam2.start()
            
            # Let camera warm up
            time.sleep(2)
            
            print("Camera initialized successfully!")
            return True
            
        except Exception as e:
            print(f"Failed to initialize camera: {e}")
            return False
    
    def cleanup(self):
        """Clean up camera resources"""
        if self.picam2:
            try:
                if self.is_recording:
                    self.picam2.stop_recording()
                self.picam2.stop()
                self.picam2.close()
                print("Camera cleaned up successfully")
            except Exception as e:
                print(f"Error during cleanup: {e}")
    
    def take_picture(self, filename=None):
        """
        Capture a high-resolution photo
        
        Args:
            filename (str): Custom filename (optional)
            
        Returns:
            str: Path to saved image or None if failed
        """
        if not self.picam2:
            print("Camera not initialized!")
            return None
        
        # Generate filename with timestamp if not provided
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"photo_{timestamp}.jpg"
        
        filepath = self.output_dir / filename
        
        try:
            print(f"Capturing photo...")
            
            # Since camera is already configured for high-res photos, just capture
            self.picam2.capture_file(str(filepath))
            
            print(f"Photo saved: {filepath}")
            print(f"Resolution: 4608x2592 pixels")
            return str(filepath)
            
        except Exception as e:
            print(f"Error taking picture: {e}")
            return None
    
    def record_video(self, duration=10, filename=None, quality="medium"):
        """
        Record video with H.264 encoding
        
        Args:
            duration (int): Recording duration in seconds
            filename (str): Custom filename (optional)
            quality (str): Video quality ("low", "medium", "high")
            
        Returns:
            str: Path to saved video or None if failed
        """
        if not self.picam2:
            print("Camera not initialized!")
            return None
        
        # Generate filename with timestamp if not provided
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"video_{timestamp}.h264"
        
        filepath = self.output_dir / filename
        
        # Quality settings
        quality_map = {
            "low": Quality.LOW,
            "medium": Quality.MEDIUM,
            "high": Quality.HIGH
        }
        
        try:
            print(f"Starting video recording...")
            print(f"Duration: {duration} seconds")
            print(f"Quality: {quality}")
            
            # Stop current configuration and reconfigure for video
            self.picam2.stop()
            
            # Configure for video recording
            video_config = self.picam2.create_video_configuration(
                main={"size": (1920, 1080)},  # Full HD
                lores={"size": (640, 480)},
                display="lores"
            )
            
            self.picam2.configure(video_config)
            
            # Set up encoder
            encoder = H264Encoder(bitrate=10000000)  # 10Mbps
            output = FileOutput(str(filepath))
            
            # Start recording
            self.picam2.start_recording(encoder, output)
            self.is_recording = True
            self.is_running = True
            
            # Record for specified duration
            start_time = time.time()
            while self.is_running and (time.time() - start_time) < duration:
                remaining = duration - (time.time() - start_time)
                print(f"\rRecording... {remaining:.1f}s remaining", end="", flush=True)
                time.sleep(0.1)
            
            # Stop recording
            self.picam2.stop_recording()
            self.is_recording = False
            
            print(f"\nVideo saved: {filepath}")
            print(f"Resolution: 1920x1080 pixels")
            
            # Try to convert to MP4 if ffmpeg is available
            mp4_filepath = self._convert_to_mp4(filepath)
            if mp4_filepath:
                return mp4_filepath
            
            return str(filepath)
            
        except Exception as e:
            print(f"Error recording video: {e}")
            self.is_recording = False
            return None
    
    def live_view(self, duration=None):
        """
        Show live camera preview
        
        Args:
            duration (int): Preview duration in seconds (None for indefinite)
        """
        if not self.picam2:
            print("Camera not initialized!")
            return
        
        try:
            print("Starting live view...")
            if duration:
                print(f"Duration: {duration} seconds")
            else:
                print("Press Ctrl+C to stop")
            
            # Stop current configuration and reconfigure for preview
            self.picam2.stop()
            
            # Configure for preview
            preview_config = self.picam2.create_preview_configuration(
                main={"size": (1920, 1080)},
                lores={"size": (640, 480)},
                display="lores"  # Use lores instead of main to avoid conflicts
            )
            
            self.picam2.configure(preview_config)
            self.picam2.start()
            
            self.is_running = True
            start_time = time.time()
            
            # Simple preview mode without GUI display
            print("Live preview active (camera streaming)...")
            print("Note: Camera is running in preview mode")
            print("To see actual preview, connect a display to your Pi")
            
            # Simple timer-based preview
            while self.is_running:
                if duration and (time.time() - start_time) >= duration:
                    break
                time.sleep(0.1)
            
            print("Live view stopped")
            
        except Exception as e:
            print(f"Error in live view: {e}")
        finally:
            print("Live view stopped")
    
    def timelapse(self, interval=5, duration_minutes=None, count=None):
        """
        Take time-lapse photography
        
        Args:
            interval (int): Seconds between photos
            duration_minutes (int): Total duration in minutes (optional)
            count (int): Number of photos to take (optional)
        """
        if not self.picam2:
            print("Camera not initialized!")
            return
        
        print(f"Starting time-lapse photography...")
        print(f"Interval: {interval} seconds between photos")
        
        if duration_minutes:
            print(f"Duration: {duration_minutes} minutes")
            end_time = time.time() + (duration_minutes * 60)
        else:
            end_time = None
        
        if count:
            print(f"Total photos: {count}")
        
        picture_count = 0
        self.is_running = True
        
        try:
            while self.is_running:
                # Check end conditions
                if end_time and time.time() >= end_time:
                    break
                if count and picture_count >= count:
                    break
                
                # Take picture with timelapse naming
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"timelapse_{timestamp}_{picture_count:04d}.jpg"
                
                if self.take_picture(filename):
                    picture_count += 1
                    print(f"Time-lapse photo {picture_count} captured")
                    
                    # Show remaining info
                    if count:
                        remaining = count - picture_count
                        print(f"  -> {remaining} photos remaining")
                    elif end_time:
                        remaining_time = (end_time - time.time()) / 60
                        print(f"  -> {remaining_time:.1f} minutes remaining")
                
                # Wait for next interval (unless this was the last photo)
                if count and picture_count >= count:
                    break
                if end_time and time.time() >= end_time:
                    break
                
                print(f"Waiting {interval} seconds for next photo...")
                for i in range(interval):
                    if not self.is_running:
                        break
                    time.sleep(1)
                    if interval > 5:  # Show countdown for longer intervals
                        remaining = interval - i - 1
                        if remaining > 0:
                            print(f"\r  -> Next photo in {remaining}s", end="", flush=True)
                
                if interval > 5:
                    print()  # New line after countdown
                    
        except KeyboardInterrupt:
            print("\nTime-lapse interrupted by user")
        
        print(f"Time-lapse completed! Total photos taken: {picture_count}")
    
    def stop_recording(self):
        """Stop current recording"""
        if self.is_recording and self.picam2:
            try:
                self.picam2.stop_recording()
                self.is_recording = False
                print("Recording stopped")
            except Exception as e:
                print(f"Error stopping recording: {e}")
    
    def _convert_to_mp4(self, h264_path):
        """
        Convert H.264 file to MP4 using ffmpeg
        
        Args:
            h264_path (Path): Path to H.264 file
            
        Returns:
            str: Path to MP4 file or None if conversion failed
        """
        try:
            import subprocess
            
            mp4_path = h264_path.with_suffix('.mp4')
            
            # Run ffmpeg conversion
            result = subprocess.run([
                'ffmpeg', '-i', str(h264_path), 
                '-c:v', 'copy', '-y',  # -y to overwrite without asking
                str(mp4_path)
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                # Remove original H.264 file
                h264_path.unlink()
                print(f"Converted to MP4: {mp4_path}")
                return str(mp4_path)
            else:
                print(f"MP4 conversion failed: {result.stderr}")
                return None
                
        except FileNotFoundError:
            print("ffmpeg not found. Install with: sudo apt install ffmpeg")
            return None
        except Exception as e:
            print(f"Error converting to MP4: {e}")
            return None


def main():
    """Main function with command-line interface"""
    parser = argparse.ArgumentParser(
        description="Raspberry Pi Camera Module 3 Controller",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s picture                    # Take a photo
  %(prog)s picture -f my_photo.jpg    # Take photo with custom name
  %(prog)s video                      # Record 10-second video
  %(prog)s video 30                   # Record 30-second video
  %(prog)s video -f my_video.h264     # Record with custom filename
  %(prog)s live                       # Live view (Ctrl+C to stop)
  %(prog)s live 60                    # Live view for 60 seconds
        """
    )
    
    parser.add_argument(
        'mode',
        choices=['picture', 'video', 'live', 'timelapse'],
        help='Camera operation mode'
    )
    
    parser.add_argument(
        'duration',
        nargs='?',
        type=int,
        help='Duration in seconds (for video and live modes) or minutes (for timelapse)'
    )
    
    parser.add_argument(
        '-f', '--filename',
        help='Custom filename for output'
    )
    
    parser.add_argument(
        '-o', '--output-dir',
        default='./captures',
        help='Output directory (default: ./captures)'
    )
    
    parser.add_argument(
        '--quality',
        choices=['low', 'medium', 'high'],
        default='medium',
        help='Video quality (default: medium)'
    )
    
    # Timelapse specific options
    parser.add_argument(
        '--interval',
        type=int,
        default=5,
        help='Interval between photos in seconds (timelapse mode, default: 5)'
    )
    
    parser.add_argument(
        '--count',
        type=int,
        help='Number of pictures to take (timelapse mode)'
    )
    
    args = parser.parse_args()
    
    # Create camera controller
    camera = PiCamera3Controller(args.output_dir)
    
    try:
        # Initialize camera
        if not camera.initialize():
            print("Failed to initialize camera")
            return 1
        
        # Execute requested mode
        if args.mode == 'picture':
            result = camera.take_picture(args.filename)
            if result:
                print(f"Success! Photo saved to: {result}")
            else:
                print("Failed to take picture")
                return 1
                
        elif args.mode == 'video':
            duration = args.duration or 10
            result = camera.record_video(
                duration=duration,
                filename=args.filename,
                quality=args.quality
            )
            if result:
                print(f"Success! Video saved to: {result}")
            else:
                print("Failed to record video")
                return 1
                
        elif args.mode == 'live':
            camera.live_view(args.duration)
            
        elif args.mode == 'timelapse':
            camera.timelapse(
                interval=args.interval,
                duration_minutes=args.duration,
                count=args.count
            )
        
        return 0
        
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        return 0
    except Exception as e:
        print(f"Unexpected error: {e}")
        return 1
    finally:
        camera.cleanup()


if __name__ == "__main__":
    sys.exit(main())