<?php

declare(strict_types=1);

use Illuminate\Support\Facades\Route;
use App\Http\Controllers\ProjectController;

Route::get('/', function () {
    return view('welcome');
});

Route::prefix('project')->group(function () {
    Route::get('/{projectId}/model-viewer', [ProjectController::class, 'modelViewer']);
});
