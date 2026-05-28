// Main application JavaScript
document.addEventListener('DOMContentLoaded', function() {
    console.log('Life Automation Assistant loaded');
    loadDashboardData();

    // Set up periodic refresh
    setInterval(loadDashboardData, 30000); // Refresh every 30 seconds
});

// Navigation
function showModule(moduleName) {
    // Update sidebar
    document.querySelectorAll('.sidebar-menu li').forEach(li => {
        li.classList.remove('active');
    });
    event.currentTarget.classList.add('active');

    // Show module
    document.querySelectorAll('.module').forEach(module => {
        module.classList.remove('active');
    });
    document.getElementById(moduleName).classList.add('active');

    // Load module-specific data
    switch(moduleName) {
        case 'price-tracker':
            loadProducts();
            break;
        case 'health-tracker':
            loadHealthData();
            break;
        case 'coding-tracker':
            loadCodingData();
            break;
        case 'study-automation':
            loadTasks();
            break;
        case 'dashboard':
            loadDashboardData();
            break;
    }
}

// Authentication
async function logout() {
    try {
        const response = await fetch('/logout');
        if (response.ok) {
            window.location.href = '/';
        }
    } catch (error) {
        console.error('Logout error:', error);
        window.location.href = '/';
    }
}

// Dashboard functions
async function loadDashboardData() {
    try {
        console.log('Loading dashboard data...');

        // Load products count
        const productsResponse = await fetch('/api/price-tracker/products');
        if (productsResponse.ok) {
            const products = await productsResponse.json();
            const productCount = Array.isArray(products) ? products.length : 0;
            document.getElementById('tracked-products').textContent = `${productCount} products being tracked`;
        }

        // Load today's health data
        const healthResponse = await fetch('/api/health/data');
        if (healthResponse.ok) {
            const healthData = await healthResponse.json();
            if (healthData && healthData.steps !== undefined) {
                document.getElementById('health-summary').textContent =
                    `${healthData.steps} steps, ${healthData.water_glasses} water glasses`;
            } else {
                document.getElementById('health-summary').textContent = 'No data logged today';
            }
        }

        // Load coding stats
        const codingResponse = await fetch('/api/coding/stats');
        if (codingResponse.ok) {
            const codingStats = await codingResponse.json();
            const totalProblems = codingStats.overview ? codingStats.overview.total_problems : 0;
            document.getElementById('coding-stats').textContent = `${totalProblems} problems solved`;
        }

        // Load pending tasks
        const tasksResponse = await fetch('/api/tasks?status=Pending');
        if (tasksResponse.ok) {
            const tasks = await tasksResponse.json();
            const taskCount = Array.isArray(tasks) ? tasks.length : 0;
            document.getElementById('pending-tasks').textContent = `${taskCount} tasks pending`;
        }

        // Load and display charts
        loadHealthChart();
        loadCodingChart();

    } catch (error) {
        console.error('Error loading dashboard data:', error);
    }
}

// Chart functions
async function loadHealthChart() {
    try {
        const response = await fetch('/api/health/summary');
        if (response.ok) {
            const healthData = await response.json();
            if (healthData && healthData.length > 0) {
                createHealthChart(healthData);
            }
        }
    } catch (error) {
        console.error('Error loading health chart:', error);
    }
}

async function loadCodingChart() {
    try {
        const response = await fetch('/api/coding/stats');
        if (response.ok) {
            const codingData = await response.json();
            if (codingData && codingData.topics && codingData.topics.length > 0) {
                createCodingChart(codingData.topics);
            }
        }
    } catch (error) {
        console.error('Error loading coding chart:', error);
    }
}

function createHealthChart(healthData) {
    const ctx = document.getElementById('health-chart');
    if (!ctx) return;

    const dates = healthData.map(d => new Date(d.date).toLocaleDateString());
    const steps = healthData.map(d => d.steps || 0);

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: dates,
            datasets: [{
                label: 'Steps',
                data: steps,
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Steps Progress'
                }
            }
        }
    });
}

function createCodingChart(topicsData) {
    const ctx = document.getElementById('coding-chart');
    if (!ctx) return;

    const topics = topicsData.map(t => t.topic);
    const counts = topicsData.map(t => t.count);

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: topics,
            datasets: [{
                data: counts,
                backgroundColor: [
                    '#667eea', '#764ba2', '#f093fb', '#ffd1ff', '#4fd1c7', '#68d391'
                ]
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: 'Problems by Topic'
                }
            }
        }
    });
}

// Price Tracker functions
async function loadProducts() {
    try {
        const response = await fetch('/api/price-tracker/products');
        if (!response.ok) {
            throw new Error('Failed to load products');
        }

        const products = await response.json();
        const productsList = document.getElementById('products-list');
        if (!productsList) return;

        productsList.innerHTML = '';

        if (!products || products.length === 0) {
            productsList.innerHTML = '<tr><td colspan="5" style="text-align: center;">No products being tracked</td></tr>';
            return;
        }

        products.forEach(product => {
            const row = document.createElement('tr');
            const currentPrice = product.current_price ? `₹${product.current_price}` : 'Not checked';
            const targetPrice = product.target_price ? `₹${product.target_price}` : '-';
            const lastChecked = product.last_checked ? new Date(product.last_checked).toLocaleString() : 'Never';

            row.innerHTML = `
                <td>${product.product_name}</td>
                <td>${currentPrice}</td>
                <td>${targetPrice}</td>
                <td>${lastChecked}</td>
                <td>
                    <button class="btn btn-danger" onclick="deleteProduct(${product.id})">Delete</button>
                </td>
            `;
            productsList.appendChild(row);
        });
    } catch (error) {
        console.error('Error loading products:', error);
        const productsList = document.getElementById('products-list');
        if (productsList) {
            productsList.innerHTML = '<tr><td colspan="5" style="text-align: center; color: red;">Error loading products</td></tr>';
        }
    }
}

async function addProduct() {
    const productName = document.getElementById('product-name');
    const productUrl = document.getElementById('product-url');
    const targetPrice = document.getElementById('target-price');

    if (!productName || !productUrl) {
        alert('Please fill in all required fields');
        return;
    }

    const name = productName.value;
    const url = productUrl.value;
    const price = targetPrice.value;

    if (!name || !url) {
        alert('Please fill in all required fields');
        return;
    }

    try {
        const response = await fetch('/api/price-tracker/products', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                product_name: name,
                url: url,
                target_price: price || null
            })
        });

        if (response.ok) {
            productName.value = '';
            productUrl.value = '';
            if (targetPrice) targetPrice.value = '';
            loadProducts();
            alert('Product added successfully!');
        } else {
            const error = await response.json();
            alert(error.error || 'Error adding product');
        }
    } catch (error) {
        console.error('Error adding product:', error);
        alert('Error adding product');
    }
}

async function deleteProduct(productId) {
    if (confirm('Are you sure you want to delete this product?')) {
        try {
            const response = await fetch(`/api/price-tracker/products/${productId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                loadProducts();
            } else {
                alert('Error deleting product');
            }
        } catch (error) {
            console.error('Error deleting product:', error);
            alert('Error deleting product');
        }
    }
}

async function checkAllPrices() {
    try {
        const response = await fetch('/api/price-tracker/check-prices', {
            method: 'POST'
        });

        if (response.ok) {
            const results = await response.json();
            loadProducts();

            // Show alerts for price drops
            results.forEach(result => {
                if (result.alert) {
                    alert(`🎉 Price alert for ${result.product_name}! Current price: ₹${result.current_price} (Target: ₹${result.target_price})`);
                }
            });

            if (results.length === 0) {
                alert('All prices checked successfully!');
            }
        }
    } catch (error) {
        console.error('Error checking prices:', error);
        alert('Error checking prices');
    }
}

// Health Tracker functions
async function loadHealthData() {
    try {
        const response = await fetch('/api/health/summary');
        if (response.ok) {
            const healthData = await response.json();
            updateHealthCharts(healthData);
        }
    } catch (error) {
        console.error('Error loading health data:', error);
    }
}

async function saveHealthData() {
    const today = new Date().toISOString().split('T')[0];

    const steps = document.getElementById('steps');
    const water = document.getElementById('water');
    const sleep = document.getElementById('sleep');
    const calories = document.getElementById('calories');
    const mood = document.getElementById('mood');

    if (!steps || !water || !sleep || !calories || !mood) {
        alert('Health form not found');
        return;
    }

    const healthData = {
        date: today,
        steps: parseInt(steps.value) || 0,
        water_glasses: parseInt(water.value) || 0,
        sleep_hours: parseFloat(sleep.value) || 0,
        calories: parseInt(calories.value) || 0,
        mood: mood.value
    };

    try {
        const response = await fetch('/api/health/data', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(healthData)
        });

        if (response.ok) {
            alert('Health data saved successfully!');
            // Clear form
            steps.value = '';
            water.value = '';
            sleep.value = '';
            calories.value = '';
            loadDashboardData();
        } else {
            alert('Error saving health data');
        }
    } catch (error) {
        console.error('Error saving health data:', error);
        alert('Error saving health data');
    }
}

function updateHealthCharts(healthData) {
    if (!healthData || healthData.length === 0) return;

    // Steps chart
    const stepsCtx = document.getElementById('steps-chart');
    if (stepsCtx) {
        new Chart(stepsCtx, {
            type: 'line',
            data: {
                labels: healthData.map(d => new Date(d.date).toLocaleDateString()),
                datasets: [{
                    label: 'Steps',
                    data: healthData.map(d => d.steps || 0),
                    borderColor: '#667eea',
                    tension: 0.4
                }]
            }
        });
    }

    // Sleep chart
    const sleepCtx = document.getElementById('sleep-chart');
    if (sleepCtx) {
        new Chart(sleepCtx, {
            type: 'bar',
            data: {
                labels: healthData.map(d => new Date(d.date).toLocaleDateString()),
                datasets: [{
                    label: 'Sleep Hours',
                    data: healthData.map(d => d.sleep_hours || 0),
                    backgroundColor: '#764ba2'
                }]
            }
        });
    }
}

// Coding Tracker functions
async function loadCodingData() {
    try {
        const [problemsResponse, statsResponse] = await Promise.all([
            fetch('/api/coding/problems'),
            fetch('/api/coding/stats')
        ]);

        if (problemsResponse.ok && statsResponse.ok) {
            const problems = await problemsResponse.json();
            const stats = await statsResponse.json();
            updateCodingCharts(stats);
        }
    } catch (error) {
        console.error('Error loading coding data:', error);
    }
}

async function addCodingProblem() {
    const today = new Date().toISOString().split('T')[0];

    const platform = document.getElementById('platform');
    const problemName = document.getElementById('problem-name');
    const topic = document.getElementById('topic');
    const timeSpent = document.getElementById('time-spent');
    const difficulty = document.getElementById('difficulty');

    if (!platform || !problemName || !topic || !timeSpent || !difficulty) {
        alert('Coding form not found');
        return;
    }

    const problemData = {
        date: today,
        platform: platform.value,
        problem_name: problemName.value,
        topic: topic.value,
        time_spent_minutes: parseInt(timeSpent.value) || 0,
        difficulty: difficulty.value
    };

    if (!problemData.problem_name || !problemData.topic) {
        alert('Please fill in all required fields');
        return;
    }

    try {
        const response = await fetch('/api/coding/problems', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(problemData)
        });

        if (response.ok) {
            alert('Problem logged successfully!');
            // Clear form
            problemName.value = '';
            topic.value = '';
            timeSpent.value = '';
            loadCodingData();
            loadDashboardData();
        } else {
            alert('Error logging problem');
        }
    } catch (error) {
        console.error('Error logging problem:', error);
        alert('Error logging problem');
    }
}

function updateCodingCharts(stats) {
    // Topics chart
    const topicsCtx = document.getElementById('topics-chart');
    if (topicsCtx && stats.topics && stats.topics.length > 0) {
        new Chart(topicsCtx, {
            type: 'doughnut',
            data: {
                labels: stats.topics.map(t => t.topic),
                datasets: [{
                    data: stats.topics.map(t => t.count),
                    backgroundColor: [
                        '#667eea', '#764ba2', '#f093fb', '#ffd1ff', '#4fd1c7'
                    ]
                }]
            }
        });
    }

    // Update overview
    const overviewDiv = document.getElementById('coding-overview');
    if (overviewDiv && stats.overview) {
        overviewDiv.innerHTML = `
            <p><strong>Total Problems:</strong> ${stats.overview.total_problems || 0}</p>
            <p><strong>Total Time:</strong> ${stats.overview.total_time || 0} minutes</p>
            <p><strong>Average Time per Problem:</strong> ${Math.round(stats.overview.avg_time_per_problem || 0)} minutes</p>
        `;
    }
}

// Study Automation functions
async function loadTasks() {
    try {
        const response = await fetch('/api/tasks?status=Pending');
        if (!response.ok) {
            throw new Error('Failed to load tasks');
        }

        const tasks = await response.json();
        const tasksList = document.getElementById('pending-tasks-list');
        if (!tasksList) return;

        tasksList.innerHTML = '';

        if (!tasks || tasks.length === 0) {
            tasksList.innerHTML = '<tr><td colspan="5" style="text-align: center;">No pending tasks</td></tr>';
            return;
        }

        tasks.forEach(task => {
            const row = document.createElement('tr');
            const priorityClass = `priority-${task.priority.toLowerCase()}`;

            row.innerHTML = `
                <td>${task.title}</td>
                <td>${task.description || '-'}</td>
                <td>${task.deadline || 'No deadline'}</td>
                <td class="${priorityClass}">${task.priority}</td>
                <td>
                    <button class="btn" onclick="completeTask(${task.id})">Complete</button>
                    <button class="btn btn-danger" onclick="deleteTask(${task.id})">Delete</button>
                </td>
            `;
            tasksList.appendChild(row);
        });
    } catch (error) {
        console.error('Error loading tasks:', error);
    }
}

async function addTask() {
    const title = document.getElementById('task-title');
    const description = document.getElementById('task-desc');
    const deadline = document.getElementById('task-deadline');
    const priority = document.getElementById('task-priority');

    if (!title) {
        alert('Task form not found');
        return;
    }

    const taskData = {
        title: title.value,
        description: description ? description.value : '',
        deadline: deadline ? deadline.value : null,
        priority: priority ? priority.value : 'Medium'
    };

    if (!taskData.title) {
        alert('Please enter a task title');
        return;
    }

    try {
        const response = await fetch('/api/tasks', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(taskData)
        });

        if (response.ok) {
            title.value = '';
            if (description) description.value = '';
            if (deadline) deadline.value = '';
            loadTasks();
            loadDashboardData();
            alert('Task added successfully!');
        } else {
            alert('Error adding task');
        }
    } catch (error) {
        console.error('Error adding task:', error);
        alert('Error adding task');
    }
}

async function completeTask(taskId) {
    try {
        const response = await fetch(`/api/tasks/${taskId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ status: 'Done' })
        });

        if (response.ok) {
            loadTasks();
            loadDashboardData();
        } else {
            alert('Error completing task');
        }
    } catch (error) {
        console.error('Error completing task:', error);
        alert('Error completing task');
    }
}

async function deleteTask(taskId) {
    if (confirm('Are you sure you want to delete this task?')) {
        try {
            const response = await fetch(`/api/tasks/${taskId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                loadTasks();
                loadDashboardData();
            } else {
                alert('Error deleting task');
            }
        } catch (error) {
            console.error('Error deleting task:', error);
            alert('Error deleting task');
        }
    }
}