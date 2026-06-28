import os, subprocess, tempfile, mimetypes
from flask import Flask, request, send_file, jsonify

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024 * 1024

ALLOWED_VIDEO = {'.mp4', '.mov', '.webm', '.mkv', '.avi', '.flv', '.m4v', '.wmv'}
ALLOWED_IMAGE = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff'}

@app.route('/ping')
def ping():
    return jsonify({'status': 'ok'})

@app.route('/')
def index():
    return send_file('index.html')

@app.route('/stretch', methods=['POST'])
def stretch():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    f = request.files['file']
    tw = request.form.get('width', type=int)
    th = request.form.get('height', type=int)

    if not tw or not th or tw < 2 or th < 2:
        return jsonify({'error': 'Invalid dimensions'}), 400
    if tw > 7680 or th > 7680:
        return jsonify({'error': 'Max dimension is 7680px'}), 400

    if tw % 2 != 0: tw += 1
    if th % 2 != 0: th += 1

    ext = os.path.splitext(f.filename)[1].lower()
    is_video = ext in ALLOWED_VIDEO
    is_image = ext in ALLOWED_IMAGE

    if not is_video and not is_image:
        return jsonify({'error': f'Unsupported file type: {ext}'}), 400

    with tempfile.TemporaryDirectory() as tmpdir:
        in_path  = os.path.join(tmpdir, f'input{ext}')
        out_ext  = ext if is_image else '.mp4'
        out_path = os.path.join(tmpdir, f'output{out_ext}')

        f.save(in_path)

        if is_image:
            cmd = ['ffmpeg', '-y', '-i', in_path, '-vf', f'scale={tw}:{th}', out_path]
        else:
            cmd = [
                'ffmpeg', '-y',
                '-i', in_path,
                '-vf', f'scale={tw}:{th}',
                '-c:v', 'libx264',
                '-preset', 'fast',
                '-crf', '18',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-movflags', '+faststart',
                out_path
            ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            return jsonify({'error': 'FFmpeg failed: ' + result.stderr[-300:]}), 500

        if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
            return jsonify({'error': 'FFmpeg produced an empty file'}), 500

        mime = 'video/mp4' if is_video else (mimetypes.guess_type(out_path)[0] or 'application/octet-stream')
        return send_file(out_path, mimetype=mime, as_attachment=True, download_name=f'stretched_{tw}x{th}{out_ext}')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    print(f'StretchIt running at http://localhost:{port}')
    app.run(host='0.0.0.0', port=port, debug=False)
