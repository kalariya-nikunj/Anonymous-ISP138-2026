# Zavix AI trading workspace

From the repository root, run `.\.venv\Scripts\zavix-web --demo` and open [the local demo](http://127.0.0.1:8765/). Omit `--demo` for the local end-of-day workspace. The expo website in `showcase/` is separate.

## Animation and data

- Drag a scene to rotate it. Use the arrows or six scene buttons to switch views. Pause stops the 3D scenes, including the globe and the backdrop behind dialogs. The price strip has its own pause button.
- **Skip intro** and Escape dismiss the opening flight. **Replay intro** plays it again. With reduced motion enabled, the dashboard opens directly and the scenes start paused.
- The skyline, network, terrain, trading floor, cube and waveform are illustrations. The two stock labels show the highest and lowest synthetic daily percentage changes. Select either label to open that stock's chart.
- The breadth globe uses one light per synthetic stock, coloured by the sign of its daily move. The index plot uses the synthetic intraday series. These displays are omitted when the synthetic market is unavailable.

## Implementation

`static/scenes.js` projects 3D coordinates onto Canvas using a perspective camera. `static/market-world.js` handles navigation events, playback and resizing. It stops drawing hidden scenes. The renderer requires no third-party scripts, storage or external requests. `static/market.css` extends the original styles, leaving `prototype.css` intact.

## Browser checks

1. Load the demo. Try skipping, replaying, rotating and pausing. Repeat at phone width and with reduced motion enabled.
2. Check all seven navigation links and all nine demo dashboard tabs. Check the data warning after a virtual order preview.
3. Open a skyline label and search for a stock. Confirm the requested chart comes into view. Check the privacy toggle and data sources dialog.
4. Scroll to market breadth. Verify the advancing and declining counts match the synthetic stocks. Change the dataset only in a disposable demo and verify the header and globe refresh.
5. For trading and end-of-day checks see [TESTING.md](../TESTING.md).
