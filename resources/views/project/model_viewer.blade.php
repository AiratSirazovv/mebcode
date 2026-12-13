<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Пример Model Viewer</title>
    <style>
        /* Компоненту нужно задать размеры, иначе он может быть невидим */
        model-viewer {
            width: 100%;
            max-width: 600px;
            height: 400px;
            margin: 20px auto;
            display: block;
        }
    </style>
</head>
<body>

<!-- 1. Подключаем библиотеку с CDN (без npm) -->
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/4.4.0/model-viewer.min.js"></script>

<!-- 2. Используем компонент как обычный HTML-тег -->
<model-viewer
    src="{{ $modelUrl }}"
    alt="3D модель астронавта"
    camera-controls
    auto-rotate
    ar
></model-viewer>

</body>
</html>
