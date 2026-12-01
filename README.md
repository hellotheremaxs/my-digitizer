# NE111 Plot Digitizer

A single-page Streamlit app for reading numerical data from a graph image. All application code and the built-in practice graph are in app.py.

## Run it on Windows

1. Install Git and uv. If you use Windows Package Manager, open PowerShell and run the commands below. Reopen PowerShell after installation.

       winget install --id Git.Git -e
       winget install --id astral-sh.uv -e

2. Sign into GitHub using your Waterloo account email, create a repository called my-digitizer, and select a Python .gitignore. Copy its HTTPS address from the green Code menu. In VS Code, open the Command Palette (Ctrl+Shift+P), choose Git: Clone, paste the address, choose a parent folder, and open the cloned repository.
3. Extract the downloaded ZIP. Copy the contents of its plot-digitizer folder into the cloned repository. app.py, pyproject.toml and uv.lock should appear together at the top level. Include the .streamlit folder for the theme. You may keep GitHub's Python .gitignore.
4. Open Terminal → New Terminal in VS Code. The prompt should be in my-digitizer. Run:

       uv sync --python 3.12
       uv run streamlit run app.py

   uv reads pyproject.toml and uv.lock, creates .venv and installs the dependencies. This package already has a project definition. Open the Local URL printed in the terminal, usually http://localhost:8501. Leave the terminal running. Ctrl+C stops the app.

## First tracing, from image to CSV

1. Start with the practice graph. Its horizontal axis is Time (s) and its vertical axis is Distance (m). Both are linear, with values ranging from 0 to 10. The sidebar defaults match.
2. Click where the axes cross at (0, 0). Next click the 10 tick on the horizontal axis at (10, 0). Finally click the 10 tick on the vertical axis at (0, 10). Click the grid intersections on the axes themselves, above or beside the printed numbers.
3. Expand Manage datasets. Enter Blue and choose Rename active dataset. Click the four blue dots from left to right. The results should be close to (2, 2), (4, 4), (6, 6), and (8, 8). Small differences come from click placement.
4. In Manage datasets type Orange, then choose Add as new dataset. Click the first two orange dots at (2, 6) and (4, 6). Switch between the datasets using the active dataset menu. Undo last point affects the selected dataset.
5. Change a coordinate in a table and press Enter. The marker moves. To place a point more precisely, select 2× or 4× zoom and use the horizontal and vertical position sliders to bring it into view.
6. Download CSV. Open it in Excel or a text editor. With all four blue points and two orange points, the file should resemble the example below. The final two rows have empty Orange cells.

       Blue,,Orange,
       Time (s),Distance (m),Time (s),Distance (m)
       2,2,2,6
       4,4,4,6
       6,6,,
       8,8,,

7. Export your data before replacing the image or refreshing the browser. Upload a PNG, JPG, GIF or TIFF to start a new tracing. Both color and greyscale work. For animated GIFs and multipage TIFFs, the app uses the first frame or page.

## How to build and explain the project

| Stage | What to implement or inspect | How to check it |
|---|---|---|
| Image input | decode opens an image with Pillow, applies its orientation, and composites transparency onto white. | Upload a greyscale TIFF and a color PNG. |
| Calibration | Calibration stores the pixel coordinates of the intersection O, horizontal reference X, and vertical reference Y, plus their known axis values. | Click the three references, then trace a tick or point whose value you know. |
| Coordinate conversion | data solves for the fractions of the two axis directions reached by a click. pixel reverses the calculation for table edits. | Rotate a graph slightly and repeat calibration using its tilted axes. |
| Multiple series | Each dataset has an ID, name, color and list of original image coordinates. The selected ID determines which list receives a click. | Create two series, undo a point and delete one series. Check the other remains intact. |
| Zoom and overlays | The app crops a region, draws markers, then converts browser click coordinates back to the original image dimensions. | Trace the same landmark at 1× and 4×. |
| CSV export | csv_table writes two columns per dataset in click order, quotes text through Python's csv module and pads shorter series with empty cells. | Open a two-series export in a text editor and inspect both header rows. |

For a rotated scan, think of O→X and O→Y as two arrows painted on the page. A click P can be written as P = O + u(X − O) + v(Y − O). The code solves two simultaneous equations for u and v. On a linear x-axis running from 0 to 10, halfway along the first arrow gives x = 5. On a log x-axis running from 1 to 100, halfway gives x = 10 because it lies halfway between the exponents 0 and 2. Each axis has its own scale setting. For semi-log paper, choose Log only for the logarithmic axis. Enter the printed tick values, including the coordinate at the intersection (often 1 on a log axis). Reference ticks farther apart usually improve accuracy.

## Publish and hand in

1. In VS Code Source Control (+), stage the project files. Commit with a descriptive message such as “Add single-page plot digitizer” and select Sync Changes or Push. Check GitHub in your browser and confirm app.py is visible at the repository root.
2. Visit https://share.streamlit.io and sign in with GitHub. Choose Create app, then Yup, I have an app. Select the repository, your pushed branch (usually main) and app.py. In Advanced settings choose Python 3.12. Click Deploy.
3. Open the deployed URL in a private browser window. Confirm the TA can access it. Repeat the practice tracing, edit one point, and download the CSV from the hosted app. If deployment fails, inspect the Cloud logs, confirm the branch and file path, and check that uv.lock and pyproject.toml were pushed.
4. Upload your reviewed app.py to LEARN and paste the live .streamlit.app URL in the submission comment box. The handout requires each student to submit their own project. Be ready to explain calibration, dataset storage and the two header rows.

Official setup references: https://docs.astral.sh/uv/getting-started/installation/ and https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
